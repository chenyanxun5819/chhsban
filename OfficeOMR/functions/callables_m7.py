"""
M7 Cloud Functions - Teacher exam workflow (answer key + student grading)
REWRITTEN VERSION: Using firebase_functions.https_fn callable format

This module implements the M7 milestone:
1. Exam creation and answer key management
2. Sheet recognition and auto-grading  
3. Result export and cleanup

Core callable functions:
- uploadAnswerKeyByImage: Scan standard answer card
- uploadAnswerKeyManually: Manual answer input
- getAnswerKey: Retrieve stored answer key
- recognizeAndGradeSheet: Recognize student sheet and compare with answer key
- batchRecognizeSheets: Batch recognition
- cleanupJobStudentData: 24-hour automatic cleanup (HTTP triggered by Cloud Scheduler)
"""

import firebase_functions
from firebase_functions import https_fn, options
import firebase_admin
from firebase_admin import firestore, storage
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta, timezone
from enum import Enum
import json
import logging
import base64
import io
import os
import sys
import cv2

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Firebase Admin SDK
try:
    if not firebase_admin._apps:
        firebase_admin.initialize_app()
except Exception as e:
    logger.warning(f"Firebase initialization: {e}")


def get_db():
    """Get Firestore client."""
    return firestore.client()


def get_storage():
    """Get Cloud Storage bucket."""
    return storage.bucket()


def to_utc_aware(dt: Optional[datetime]) -> Optional[datetime]:
    """Normalize datetime to UTC-aware for safe comparisons."""
    if dt is None or not isinstance(dt, datetime):
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _coerce_positive_int(value: Any) -> Optional[int]:
    """Convert value to a positive integer if possible."""
    if value is None:
        return None
    try:
        ivalue = int(value)
    except (TypeError, ValueError):
        return None
    return ivalue if ivalue > 0 else None


def get_student_data_retention_hours(db) -> int:
    """Read student data retention hours from settings/global."""
    try:
        settings_doc = db.collection("settings").document("global").get()
        settings = settings_doc.to_dict() if settings_doc.exists else {}
        configured = _coerce_positive_int((settings or {}).get("studentDataRetentionHours"))
        if configured:
            return configured
    except Exception as e:
        logger.warning(f"Failed to read studentDataRetentionHours from settings/global: {e}")
    return DEFAULT_STUDENT_DATA_RETENTION_HOURS


def get_global_settings(db) -> Dict[str, Any]:
    """Read Firestore settings/global (operational parameters; never hard-code)."""
    try:
        settings_doc = db.collection("settings").document("global").get()
        return (settings_doc.to_dict() or {}) if settings_doc.exists else {}
    except Exception as e:
        logger.warning(f"Failed to read settings/global: {e}")
        return {}


def get_positive_int_setting(settings: Dict[str, Any], key: str, default: int) -> int:
    """Return settings[key] when it is a positive integer, otherwise `default`."""
    value = _coerce_positive_int((settings or {}).get(key))
    return value if value else default


def resolve_daily_sheet_limit(db, settings: Dict[str, Any], email: Optional[str]) -> int:
    """Daily sheet (page) limit: a per-teacher override beats the global default."""
    limit = get_positive_int_setting(
        settings, "defaultDailySheetsPerUser", DEFAULT_DAILY_SHEETS_PER_TEACHER
    )
    if email:
        try:
            user_doc = db.collection("allowedUsers").document(email.lower()).get()
            if user_doc.exists:
                user_data = user_doc.to_dict() or {}
                override = _coerce_positive_int(
                    user_data.get("dailyQuota") or user_data.get("dailyQuotaOverride")
                )
                if override:
                    limit = override
        except Exception as e:
            logger.warning(f"Failed to read dailyQuota for {email}: {e}")
    return limit


def reserve_daily_quota(db, uid: str, pages: int, daily_limit: int) -> int:
    """Atomically charge `pages` to usage/{today}.users.{uid}; raise if over limit.

    Shares the counter used by the M5 `recognize_sheet` endpoint, so both flows
    count against one daily quota, and charges *before* processing (PLAN.md §9.4).

    Returns the new daily total; raises HttpsError(QUOTA_EXCEEDED) when exceeded.
    """
    today = datetime.now(MYT).strftime("%Y-%m-%d")
    usage_ref = db.collection("usage").document(today)
    outcome: Dict[str, Any] = {}

    @firestore.transactional
    def _charge(transaction):
        snapshot = usage_ref.get(transaction=transaction)
        data = snapshot.to_dict() if snapshot.exists else {}
        used = int((data.get("users") or {}).get(uid) or 0)
        if used + pages > daily_limit:
            outcome["exceeded"] = (used, daily_limit)
            return
        transaction.set(usage_ref, {"users": {uid: used + pages}}, merge=True)
        outcome["used"] = used + pages

    _charge(db.transaction())

    if "exceeded" in outcome:
        used, limit = outcome["exceeded"]
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
            f"QUOTA_EXCEEDED: 今日已使用 {used}/{limit} 张，本次需 {pages} 张，请明日再试",
        )
    return outcome.get("used", pages)


# ========== CONSTANTS & ENUMS ==========

DEFAULT_STUDENT_DATA_RETENTION_HOURS = 24
MAX_ANSWER_KEY_SIZE = 1000
MIN_QUESTION_COUNT = 10
MAX_QUESTION_COUNT = 100

ANSWER_CHOICES = ["A", "B", "C", "D", "E"]
PRESET_EXAM_SCOPES = {"小考", "期中考", "期初考", "期末考", "入学考"}

# Malaysia time (UTC+8): day boundary for the daily quota, matching the M5 endpoint.
MYT = timezone(timedelta(hours=8))

# Fallbacks only — live values always come from Firestore `settings/global`
# (PLAN.md §9.4: 运营参数一律读取 settings/global，不得写死，修改后无需重新部署).
DEFAULT_MAX_FILE_MB = 15
DEFAULT_MAX_PAGES_PER_UPLOAD = 10
DEFAULT_DAILY_SHEETS_PER_TEACHER = 100

# ---- Cloud Functions (2nd gen) runtime options, shared by every callable ----
# * memory 1 GiB: recognising a 300 DPI sheet with OpenCV + PDF rendering needs
#   more than the 256 MiB platform default — an instance was OOM-killed at
#   349 MiB, which the browser surfaced as HTTP 503 + a CORS error.
# * concurrency 1: image work is memory-heavy; Cloud Run's default (many requests
#   sharing one instance) would blow the memory limit again.
# * min_instances 0 / max_instances 3: cost guardrails (PLAN.md §9.3); min 0 means
#   no idle billing.
# * invoker "public": callables verify the caller's token themselves, and an
#   explicit invoker makes firebase-tools re-apply allUsers/run.invoker on
#   *updates* too (it ignores an absent invoker) — otherwise the frontend breaks
#   with CORS/403 right after an update deploy.
CALLABLE_OPTIONS: Dict[str, Any] = dict(
    region="us-central1",
    memory=options.MemoryOption.GB_1,
    timeout_sec=120,
    min_instances=0,
    max_instances=3,
    concurrency=1,
    invoker="public",
)

# recognizeExamSheet may recognise a whole scanned PDF (one sheet per page) in a
# single call, so it gets a longer timeout than the other callables. The page
# count is bounded by settings/global.maxPagesPerUpload, keeping the worst case
# finite (and the deployment stays cheap: pay-per-use, min_instances 0).
RECOGNIZE_CALLABLE_OPTIONS: Dict[str, Any] = {**CALLABLE_OPTIONS, "timeout_sec": 300}


class AnswerKeySource(str, Enum):
    """Source of answer key."""
    SCANNED = "scanned"
    MANUAL = "manual"


class GradingStatus(str, Enum):
    """Answer status after grading."""
    CORRECT = "correct"
    WRONG = "wrong"
    UNANSWERED = "unanswered"


# ========== AUTHENTICATION & AUTHORIZATION ==========

def require_auth(req: https_fn.CallableRequest) -> tuple[str, str, Optional[str]]:
    """
    Verify that the request is authenticated and user has proper role.
    
    Returns:
        (uid, role, org_id) tuple
    
    Raises:
        https_fn.HttpsError if auth fails
    """
    if req.auth is None:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.UNAUTHENTICATED,
            "Must be signed in to call this function"
        )
    
    uid = req.auth.uid
    role = req.auth.token.get("role", "").lower()
    org_id = req.auth.token.get("orgId")
    
    # Check if user has allowed role
    if role not in ("teacher", "super_admin"):
        logger.warning(f"Unauthorized role access attempt: {uid} with role {role}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.PERMISSION_DENIED,
            f"Role '{role}' is not authorized for this operation"
        )
    
    # For teachers, check if account is active
    if role == "teacher":
        db = get_db()
        email = req.auth.token.get("email", "").lower()
        
        try:
            user_doc = db.collection("allowedUsers").document(email).get()
            if not user_doc.exists:
                logger.warning(f"User document not found: {email}")
                raise https_fn.HttpsError(
                    https_fn.FunctionsErrorCode.PERMISSION_DENIED,
                    "User account not found in system"
                )
            
            user_data = user_doc.to_dict()
            if not user_data.get("active", False):
                logger.warning(f"Inactive user access attempt: {email}")
                raise https_fn.HttpsError(
                    https_fn.FunctionsErrorCode.PERMISSION_DENIED,
                    "User account is inactive"
                )
        except Exception as e:
            if isinstance(e, https_fn.HttpsError):
                raise
            logger.error(f"Error checking user status: {e}")
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INTERNAL,
                "Error checking user authorization status"
            )
    
    return uid, role, org_id


def verify_job_ownership(db, job_id: str, uid: str, role: str) -> Dict[str, Any]:
    """
    Verify that user owns the job (or is super_admin).
    
    Returns:
        Job document data
    
    Raises:
        https_fn.HttpsError if job doesn't exist or user doesn't have permission
    """
    try:
        job_doc = db.collection("jobs").document(job_id).get()
        
        if not job_doc.exists:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.NOT_FOUND,
                f"Job '{job_id}' not found"
            )
        
        job_data = job_doc.to_dict()
        job_owner_uid = job_data.get("createdBy") or job_data.get("uid")
        
        # Only owner or super_admin can access
        if role != "super_admin" and job_owner_uid != uid:
            logger.warning(f"Unauthorized job access: {uid} trying to access job created by {job_owner_uid}")
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.PERMISSION_DENIED,
                "You do not have permission to access this job"
            )
        
        return job_data
        
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error verifying job ownership: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            "Error verifying job access"
        )


def verify_exam_ownership(db, exam_id: str, uid: str, role: str) -> tuple[Dict[str, Any], Any]:
    """Verify that user owns the exam (or is super_admin)."""
    try:
        exam_ref = db.collection("exams").document(exam_id)
        exam_doc = exam_ref.get()
        if not exam_doc.exists:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.NOT_FOUND,
                f"Exam '{exam_id}' not found"
            )

        exam_data = exam_doc.to_dict() or {}
        owner_uid = exam_data.get("uid")
        if role != "super_admin" and owner_uid != uid:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.PERMISSION_DENIED,
                "You do not have permission to access this exam"
            )
        return exam_data, exam_ref
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error verifying exam ownership: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            "Error verifying exam access"
        )


# ========== HELPER FUNCTIONS ==========

def compare_answers(student_answers: List[str], standard_answers: List[str]) -> Dict[str, Any]:
    """
    Compare student answers with standard answers and calculate score.
    
    Args:
        student_answers: Recognized student answers from OMR
        standard_answers: Standard answer key
    
    Returns:
        Dict with correctness list and counts
    """
    if len(student_answers) != len(standard_answers):
        raise ValueError("Answer lists must have same length")
    
    correctness = []
    correct_count = 0
    wrong_count = 0
    unanswered_count = 0
    
    for i, (student_ans, standard_ans) in enumerate(
        zip(student_answers, standard_answers)
    ):
        if student_ans == "blank" or not student_ans:
            correctness.append(GradingStatus.UNANSWERED.value)
            unanswered_count += 1
        elif student_ans.upper() == standard_ans.upper():
            correctness.append(GradingStatus.CORRECT.value)
            correct_count += 1
        else:
            correctness.append(GradingStatus.WRONG.value)
            wrong_count += 1
    
    # Calculate score (100 questions = 4.0 score)
    total_questions = len(standard_answers)
    score = (correct_count / total_questions) * 4.0 if total_questions > 0 else 0.0
    
    return {
        "correctness": correctness,
        "correct_count": correct_count,
        "wrong_count": wrong_count,
        "unanswered_count": unanswered_count,
        "score": round(score, 2)
    }


# ========== OMR RECOGNITION (omr_core integration) ==========

# Friendly template name -> layout template id
TEMPLATE_ALIASES = {
    "T100": "T100-A4-v1",
    "T100-A4": "T100-A4-v1",
    "T100-A4-v1": "T100-A4-v1",
    "T060": "T060-A4-v1",
    "T060-A4": "T060-A4-v1",
    "T060-A4-v1": "T060-A4-v1",
}

# Default question count per template (used when a job is created)
TEMPLATE_QUESTION_COUNT = {
    "T100-A4-v1": 100,
    "T060-A4-v1": 60,
}

# Module-scope caches reused across warm invocations
_LAYOUT_CACHE: Dict[str, Any] = {}
_OMR_CONFIG: Optional[dict] = None


def _functions_dir() -> str:
    """Directory that contains this module (the deployed functions/ folder)."""
    return os.path.dirname(os.path.abspath(__file__))


def _ensure_import_path() -> None:
    """Make sure functions/ is importable (provides omr_core and sheetgen)."""
    func_dir = _functions_dir()
    if func_dir not in sys.path:
        sys.path.insert(0, func_dir)


def resolve_template_id(template: Optional[str]) -> str:
    """Map a friendly template name (T100-A4) to a layout id (T100-A4-v1)."""
    if not template:
        return "T100-A4-v1"
    key = str(template).strip()
    return TEMPLATE_ALIASES.get(key, key)


def load_layout(template: Optional[str]):
    """Load (and cache) the LayoutConfig for a template id."""
    template_id = resolve_template_id(template)
    if template_id in _LAYOUT_CACHE:
        return _LAYOUT_CACHE[template_id]

    _ensure_import_path()
    from sheetgen.layout import LayoutConfig

    layout_file = os.path.join(_functions_dir(), "layouts", f"{template_id}.layout.json")
    if not os.path.exists(layout_file):
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
            f"Unknown template '{template}'. No layout file at {layout_file}"
        )

    with open(layout_file, "r", encoding="utf-8") as fh:
        layout = LayoutConfig.from_dict(json.load(fh))

    _LAYOUT_CACHE[template_id] = layout
    return layout


def get_omr_config() -> dict:
    """Load (and cache) the omr_core configuration."""
    global _OMR_CONFIG
    if _OMR_CONFIG is None:
        _ensure_import_path()
        from omr_core.pipeline import load_config
        _OMR_CONFIG = load_config()
    return _OMR_CONFIG


def decode_base64_image(image_data: str) -> bytes:
    """Decode base64 (optionally a data: URL) into raw image/PDF bytes."""
    if not image_data or not isinstance(image_data, str):
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
            "imageData is required and must be a base64 string"
        )
    payload = image_data.strip()
    if payload.startswith("data:") and "," in payload:
        payload = payload.split(",", 1)[1]
    try:
        return base64.b64decode(payload)
    except Exception as e:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
            f"imageData is not valid base64: {e}"
        )


def normalize_question_count(value: Any) -> int:
    """Validate question count and return normalized integer."""
    try:
        count = int(value)
    except Exception:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
            "questionCount must be an integer"
        )
    if count < MIN_QUESTION_COUNT or count > MAX_QUESTION_COUNT:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
            f"questionCount must be between {MIN_QUESTION_COUNT} and {MAX_QUESTION_COUNT}"
        )
    return count


def pick_template_by_question_count(question_count: int) -> str:
    """Map question count to template id."""
    return "T060-A4-v1" if question_count <= 60 else "T100-A4-v1"


def normalize_option_count(value: Any) -> int:
    """Validate option count (4 or 5)."""
    try:
        option_count = int(value)
    except Exception:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
            "optionCount must be an integer"
        )
    if option_count not in (4, 5):
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
            "optionCount must be 4 or 5"
        )
    return option_count


def parse_scope(scope: Optional[str], scope_custom: Optional[str]) -> tuple[str, Optional[str]]:
    """Normalize scope selection."""
    scope = (scope or "").strip()
    custom = (scope_custom or "").strip()
    if scope == "自填":
        if not custom:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "scopeCustom is required when examScope is 自填"
            )
        return "自填", custom

    if scope not in PRESET_EXAM_SCOPES:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
            f"examScope must be one of: {sorted(PRESET_EXAM_SCOPES)} or 自填"
        )
    return scope, None


def normalize_answer_list(raw_answers: Any, question_count: int, option_count: int) -> List[str]:
    """Normalize manual answer array and validate count/options."""
    if not isinstance(raw_answers, list) or not raw_answers:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
            "answers must be a non-empty array"
        )
    normalized = []
    allowed_choices = ANSWER_CHOICES[:option_count]
    for idx, ans in enumerate(raw_answers):
        if not isinstance(ans, str):
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                f"Answer {idx + 1} must be a string"
            )
        value = ans.strip().upper()
        if value not in allowed_choices:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                f"Answer {idx + 1} must be one of {allowed_choices}"
            )
        normalized.append(value)

    if len(normalized) != question_count:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
            f"Answer count mismatch: expected {question_count}, got {len(normalized)}"
        )
    return normalized


def normalize_recognized_answers(
    recognized_answers: List[str],
    recognized_confidences: List[float],
    question_count: int,
) -> tuple[List[str], List[float]]:
    """Normalize recognized answers to configured question count.

    - exact length: pass through
    - longer length: require extra answers are all blank, then truncate
    - shorter length: reject
    """
    if len(recognized_answers) < question_count:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
            f"Answer count mismatch: expected {question_count}, got {len(recognized_answers)}"
        )

    if len(recognized_answers) == question_count:
        return recognized_answers, recognized_confidences

    extra_answers = recognized_answers[question_count:]
    has_non_blank_extra = any((a or "").strip().upper() != "BLANK" for a in extra_answers)
    if has_non_blank_extra:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
            f"Answer count mismatch: expected {question_count}, got {len(recognized_answers)} "
            f"(extra questions contain marked answers)"
        )

    return (
        recognized_answers[:question_count],
        recognized_confidences[:question_count] if recognized_confidences else [],
    )


def decode_base64_pdf(pdf_data: str) -> bytes:
    """Decode and validate a base64 PDF payload."""
    pdf_bytes = decode_base64_image(pdf_data)
    if not pdf_bytes.startswith(b"%PDF"):
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
            "questionPaper must be a PDF file"
        )
    return pdf_bytes


def build_exam_qr_payload(
    exam_id: str,
    uid: str,
    template_id: str,
    option_count: int,
    question_count: int,
) -> str:
    """Build the dedicated QR payload for one exam."""
    return (
        f"OEX1|examId={exam_id}|uid={uid}|template={template_id}|"
        f"opt={option_count}|q={question_count}"
    )


def parse_exam_qr_payload(payload: str) -> Dict[str, str]:
    """Parse and validate an exam QR payload."""
    if not payload:
        raise ValueError("empty payload")
    parts = payload.strip().split("|")
    if not parts or parts[0] != "OEX1":
        raise ValueError("unsupported QR format")
    data: Dict[str, str] = {}
    for item in parts[1:]:
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        data[key] = value
    return data


def decode_qr_payload_from_image(gray) -> str:
    """Decode the dedicated exam QR payload from one decoded grayscale image."""
    detector = cv2.QRCodeDetector()
    payload, _, _ = detector.detectAndDecode(gray)
    return payload or ""


def extract_qr_payload(image_bytes: bytes) -> str:
    """Extract QR payload from the first page/image."""
    _ensure_import_path()
    from omr_core import pdfio

    pages = list(pdfio.read_bytes(image_bytes, filename="qr-source"))
    if not pages:
        return ""
    return decode_qr_payload_from_image(pages[0])


def verify_exam_qr_payload(
    payload: str,
    exam_data: Dict[str, Any],
    exam_id: str,
    uid: str,
) -> None:
    """Verify a decoded QR payload matches the specified exam."""
    if not payload:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
            "未检测到专属二维码，请使用该试卷下载的专属答题纸"
        )
    try:
        qr_data = parse_exam_qr_payload(payload)
    except ValueError as e:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
            f"二维码格式无效: {e}"
        )

    expected_exam_id = str(exam_id)
    expected_uid = str(exam_data.get("uid") or uid)
    expected_template = str(exam_data.get("templateId") or "")
    expected_opt = str(int(exam_data.get("optionCount") or 5))
    expected_q = str(int(exam_data.get("questionCount") or 0))

    if qr_data.get("examId") != expected_exam_id:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
            "二维码与当前试卷不匹配（examId 不一致）"
        )
    if qr_data.get("uid") != expected_uid:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
            "二维码与当前教师不匹配"
        )
    if qr_data.get("template") != expected_template:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
            "二维码模板信息不匹配"
        )
    if qr_data.get("opt") != expected_opt or qr_data.get("q") != expected_q:
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
            "二维码题型信息不匹配"
        )


def verify_exam_qr_match(
    image_bytes: bytes,
    exam_data: Dict[str, Any],
    exam_id: str,
    uid: str,
) -> None:
    """Verify the uploaded sheet belongs to the specified exam via dedicated QR."""
    verify_exam_qr_payload(extract_qr_payload(image_bytes), exam_data, exam_id, uid)


def load_layout_for_exam(template: Optional[str], option_count: Optional[int], id_digits: int):
    """Load layout for an exam; dynamic for 4/5 options when needed."""
    if option_count in (4, 5):
        template_id = resolve_template_id(template)
        _ensure_import_path()
        from sheetgen.layout import TemplatePresets

        if template_id.startswith("T060"):
            return TemplatePresets.T060_A4_v1(
                id_digits=id_digits,
                option_count=option_count,
                include_name_line=True,
            )
        if template_id.startswith("T100"):
            return TemplatePresets.T100_A4_v1(
                id_digits=id_digits,
                option_count=option_count,
                include_name_line=True,
            )
    return load_layout(template)


def recognize_sheet_image(
    image_bytes: bytes,
    template: Optional[str],
    option_count: Optional[int] = None,
    id_digits: int = 5,
    page_index: int = 0,
    gray_image: Any = None,
    question_count: Optional[int] = None,
) -> Dict[str, Any]:
    """Run the omr_core pipeline on raw image bytes (or one pre-decoded page).

    `image_bytes` may be a single image or a multi-page PDF; `page_index` selects
    which page to recognise. Pass `gray_image` (an already-decoded grayscale page)
    to skip re-parsing the source for every page when processing a whole document.
    
    `question_count` is optional; if provided, marks answers beyond this count
    with warning='excess_answer' (M9 step (e)).

    Returns answers (one entry per question; 'blank' for empty/multi/ambiguous),
    per-question confidence, the recognised student id and the pipeline status.
    """
    _ensure_import_path()
    from omr_core.pipeline import recognize

    layout = load_layout_for_exam(template, option_count, id_digits)
    config = get_omr_config()

    result = recognize(
        image_bytes,
        layout,
        config,
        page_index=page_index,
        gray_image=gray_image,
        question_count=question_count,
    )

    answers: List[str] = []
    confidences: List[float] = []
    for ans in result.answers:
        if ans.status == "single" and ans.choices:
            choice = ans.choices[0]
            answers.append(choice)
            confidences.append(round(float(ans.scores.get(choice, 0.0)), 4))
        else:
            # blank / multi / ambiguous are treated as unanswered
            answers.append("blank")
            confidences.append(0.0)

    student_id = None
    if result.student_id and result.student_id.value:
        student_id = result.student_id.value

    return {
        "answers": answers,
        "confidences": confidences,
        "status": result.status,
        "error": result.error.model_dump() if result.error else None,
        "studentId": student_id,
        "summary": result.summary.model_dump(),
        "timingMs": result.timing_ms,
    }


def _error_text(error: Exception) -> str:
    """Return a readable message for an exception (HttpsError carries .message)."""
    message = getattr(error, "message", None)
    if message:
        return str(message)
    return str(error) or error.__class__.__name__


def _grade_and_store_exam_result(
    db,
    exam_id: str,
    exam_data: Dict[str, Any],
    uid: str,
    recognized: Dict[str, Any],
    standard_answers: List[str],
    option_count: int,
    page_index: int,
    now: datetime,
    expires_at: datetime,
) -> Dict[str, Any]:
    """Grade one recognised page and persist it as an `examResults` document.

    Raises on a bad page; callers treat that as a per-page failure so the rest of
    a scanned batch can still be processed and reported.
    """
    if recognized["status"] == "failed":
        detail = recognized.get("error") or {}
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
            f"Recognition failed: {detail.get('code', 'UNKNOWN')} - {detail.get('message', '')}"
        )

    student_answers = recognized["answers"]
    student_confidences = recognized.get("confidences", [])
    student_answers, student_confidences = normalize_recognized_answers(
        student_answers,
        student_confidences,
        len(standard_answers),
    )
    if option_count == 4 and any(a == "E" for a in student_answers):
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
            "识别到 E 选项，但此试卷答案数为 4（ABCD）"
        )

    grading = compare_answers(student_answers, standard_answers)
    student_id = recognized.get("studentId") or "unknown"
    result_ref = db.collection("examResults").document()
    result_ref.set({
        "examId": exam_id,
        "uid": uid,
        "orgId": exam_data.get("orgId"),
        "studentId": student_id,
        "pageIndex": page_index,
        "recognizedAnswers": student_answers,
        "recognizedConfidences": student_confidences,
        "correctCount": grading["correct_count"],
        "wrongCount": grading["wrong_count"],
        "blankCount": grading["unanswered_count"],
        "score": grading["score"],
        "correctness": grading["correctness"],
        "createdAt": now,
        "expiresAt": expires_at,
    })

    return {
        "resultId": result_ref.id,
        "studentId": student_id,
        "pageIndex": page_index,
        "correctCount": grading["correct_count"],
        "wrongCount": grading["wrong_count"],
        "blankCount": grading["unanswered_count"],
        "score": grading["score"],
    }


# ========== EXAM-LIST CALLABLE FUNCTIONS ==========

@https_fn.on_call(**CALLABLE_OPTIONS)
def createExamRecord(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """Create immutable exam record (metadata + question PDF)."""
    try:
        uid, role, org_id = require_auth(req)
        params = req.data or {}

        exam_name = (params.get("examName") or "").strip()
        if not exam_name:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "examName is required"
            )

        scope, scope_custom = parse_scope(params.get("examScope"), params.get("scopeCustom"))
        question_count = normalize_question_count(params.get("questionCount"))
        option_count = normalize_option_count(params.get("optionCount", 5))
        template_id = pick_template_by_question_count(question_count)
        id_digits = 5
        if org_id:
            org_doc = get_db().collection("orgs").document(org_id).get()
            if org_doc.exists:
                org_data = org_doc.to_dict() or {}
                id_digits = int((org_data.get("studentId") or {}).get("digits") or 5)

        question_pdf_data = params.get("questionPdfData")
        if not question_pdf_data:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "questionPdfData is required"
            )
        question_pdf_bytes = decode_base64_pdf(question_pdf_data)

        now = datetime.now(timezone.utc)
        db = get_db()
        exam_name_lower = exam_name.lower()
        user_exam_docs = db.collection("exams").where("uid", "==", uid).stream()
        for existing in user_exam_docs:
            existing_name_lower = str((existing.to_dict() or {}).get("examNameLower") or "").lower()
            if existing_name_lower == exam_name_lower:
                raise https_fn.HttpsError(
                    https_fn.FunctionsErrorCode.ALREADY_EXISTS,
                    "试卷名称不可重复，请使用其他名称"
                )

        exam_ref = db.collection("exams").document()

        pdf_path = f"exams/{uid}/{exam_ref.id}/question-paper.pdf"
        pdf_blob = get_storage().blob(pdf_path)
        pdf_blob.upload_from_string(question_pdf_bytes, content_type="application/pdf")

        exam_ref.set({
            "uid": uid,
            "orgId": org_id,
            "examName": exam_name,
            "examNameLower": exam_name_lower,
            "examScope": scope,
            "scopeCustom": scope_custom,
            "questionCount": question_count,
            "optionCount": option_count,
            "idDigits": id_digits,
            "templateId": template_id,
            "status": "draft",
            "questionPaper": {
                "path": pdf_path,
                "sizeBytes": len(question_pdf_bytes),
                "contentType": "application/pdf",
            },
            "immutable": True,
            "createdAt": now,
            "lastModified": now,
        })

        return {
            "success": True,
            "data": {
                "examId": exam_ref.id,
                "examName": exam_name,
                "examScope": scope,
                "scopeCustom": scope_custom,
                "questionCount": question_count,
                "optionCount": option_count,
                "templateId": template_id,
                "status": "draft",
            },
        }
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in createExamRecord: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**CALLABLE_OPTIONS)
def listExamRecords(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """List immutable exams created by the current teacher."""
    try:
        uid, role, org_id = require_auth(req)
        docs = get_db().collection("exams").where("uid", "==", uid).stream()
        exams = []
        for doc in docs:
            data = doc.to_dict() or {}
            answer_key = data.get("answerKey") or {}
            exams.append({
                "examId": doc.id,
                "examName": data.get("examName"),
                "examScope": data.get("examScope"),
                "scopeCustom": data.get("scopeCustom"),
                "questionCount": data.get("questionCount"),
                "optionCount": data.get("optionCount", 5),
                "templateId": data.get("templateId"),
                "createdAt": data.get("createdAt"),
                "status": data.get("status", "draft"),
                "answerSource": answer_key.get("source"),
                "answerCount": len(answer_key.get("answers", [])),
                "hasAnswerKey": bool(answer_key),
                "answerList": answer_key.get("answers", []),
                "immutable": data.get("immutable", True),
            })

        exams.sort(
            key=lambda item: item.get("createdAt").timestamp()
            if hasattr(item.get("createdAt"), "timestamp") else 0,
            reverse=True,
        )

        return {"success": True, "data": {"exams": exams}}
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in listExamRecords: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**CALLABLE_OPTIONS)
def setExamAnswerKey(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """Set answer key for an existing exam (manual or scanned dedicated sheet)."""
    try:
        uid, role, org_id = require_auth(req)
        params = req.data or {}
        exam_id = params.get("examId")
        answer_mode = (params.get("answerMode") or "").strip().lower()
        allow_update = bool(params.get("allowUpdate"))

        if not exam_id:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "examId is required"
            )
        if answer_mode not in ("manual", "image"):
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "answerMode must be 'manual' or 'image'"
            )

        db = get_db()
        exam_data, exam_ref = verify_exam_ownership(db, exam_id, uid, role)
        has_existing_answer = bool((exam_data.get("answerKey") or {}).get("answers"))
        if has_existing_answer and not allow_update:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
                "此试卷已设置答案，不可再次修改"
            )
        if allow_update and answer_mode != "manual":
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "修正模式仅支持手动答案"
            )

        question_count = int(exam_data.get("questionCount") or 0)
        option_count = int(exam_data.get("optionCount") or 5)
        id_digits = int(exam_data.get("idDigits") or 5)
        template_id = exam_data.get("templateId")

        if answer_mode == "manual":
            answers = normalize_answer_list(params.get("answers"), question_count, option_count)
            confidence = [1.0] * len(answers)
            source = AnswerKeySource.MANUAL.value
        else:
            answer_image_data = params.get("answerImageData")
            if not answer_image_data:
                raise https_fn.HttpsError(
                    https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                    "answerImageData is required for image answer mode"
                )
            image_bytes = decode_base64_image(answer_image_data)
            verify_exam_qr_match(image_bytes, exam_data, exam_id, uid)

            recognized = recognize_sheet_image(
                image_bytes, template_id, option_count, id_digits
            )
            if recognized["status"] == "failed":
                detail = recognized.get("error") or {}
                raise https_fn.HttpsError(
                    https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                    f"Recognition failed: {detail.get('code', 'UNKNOWN')} - {detail.get('message', '')}"
                )
            answers = recognized["answers"]
            confidence = recognized["confidences"]
            source = AnswerKeySource.SCANNED.value
            answers, confidence = normalize_recognized_answers(
                answers, confidence, question_count
            )
            if option_count == 4 and any(a == "E" for a in answers):
                raise https_fn.HttpsError(
                    https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
                    "识别到 E 选项，但当前答案数为 4（ABCD）"
                )

        now = datetime.now(timezone.utc)
        exam_ref.update({
            "answerKey": {
                "answers": answers,
                "confidence": confidence,
                "source": source,
                "uploadedAt": now,
                "frozen": True,
                "uploadedBy": uid,
            },
            "status": "answer_ready",
            "lastModified": now,
        })

        return {
            "success": True,
            "data": {
                "examId": exam_id,
                "answerCount": len(answers),
                "source": source,
                "status": "answer_ready",
            }
        }
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in setExamAnswerKey: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**CALLABLE_OPTIONS)
def deleteExamRecord(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """Delete one exam and its related temporary recognition results."""
    try:
        uid, role, org_id = require_auth(req)
        exam_id = (req.data or {}).get("examId")
        if not exam_id:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "examId is required"
            )

        db = get_db()
        exam_data, exam_ref = verify_exam_ownership(db, exam_id, uid, role)

        deleted_results = 0
        result_docs = db.collection("examResults").where("examId", "==", exam_id).stream()
        for result_doc in result_docs:
            result_doc.reference.delete()
            deleted_results += 1

        question_path = (exam_data.get("questionPaper") or {}).get("path")
        if question_path:
            get_storage().blob(question_path).delete()

        exam_ref.delete()
        return {
            "success": True,
            "data": {"examId": exam_id, "deletedResults": deleted_results},
        }
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in deleteExamRecord: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**RECOGNIZE_CALLABLE_OPTIONS)
def recognizeExamSheet(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """Recognize every page of the uploaded sheet(s) for a specific exam.

    The uploaded file may be a single image or a multi-page PDF produced by a
    document scanner (continuous scanning). Every page is recognised, graded and
    stored as its own `examResults` document, so the number of results matches the
    number of pages in the uploaded file.
    """
    try:
        uid, role, org_id = require_auth(req)
        params = req.data or {}
        exam_id = params.get("examId")
        image_data = params.get("imageData")
        if not exam_id or not image_data:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "examId and imageData are required"
            )

        db = get_db()
        exam_data, _ = verify_exam_ownership(db, exam_id, uid, role)
        has_answer_key = bool((exam_data.get("answerKey") or {}).get("answers"))
        if exam_data.get("status") != "answer_ready" and not has_answer_key:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
                "该试卷尚未输入标准答案，不能开始识别"
            )
        template_id = exam_data.get("templateId")
        option_count = int(exam_data.get("optionCount") or 5)
        id_digits = int(exam_data.get("idDigits") or 5)
        standard_answers = (exam_data.get("answerKey") or {}).get("answers", [])
        if not standard_answers:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
                "Answer key not found for this exam"
            )

        image_bytes = decode_base64_image(image_data)

        # ---- Operational guardrails (PLAN.md §9.4) ----
        # Every limit comes from settings/global, so an admin can change them
        # without redeploying anything.
        settings = get_global_settings(db)
        max_file_mb = get_positive_int_setting(settings, "maxFileMB", DEFAULT_MAX_FILE_MB)
        max_pages = get_positive_int_setting(
            settings, "maxPagesPerUpload", DEFAULT_MAX_PAGES_PER_UPLOAD
        )

        size_mb = len(image_bytes) / (1024 * 1024)
        if size_mb > max_file_mb:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
                f"档案大小 {size_mb:.1f} MB 超过上限 {max_file_mb} MB"
                "（可由管理者调整 settings/global.maxFileMB，无需重新部署）",
            )

        _ensure_import_path()
        from omr_core import pdfio

        try:
            total_pages = pdfio.count_pages(image_bytes, filename="upload")
        except ValueError as count_error:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                f"无法读取上传档案: {count_error}",
            )
        if total_pages <= 0:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "上传档案没有可识别的页面",
            )
        if total_pages > max_pages:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
                f"页数 {total_pages} 超过单次上限 {max_pages} 页"
                "（可由管理者调整 settings/global.maxPagesPerUpload，无需重新部署）",
            )

        # Daily quota: counted by pages, reserved before processing (PLAN §9.4).
        email = req.auth.token.get("email") if req.auth else None
        daily_limit = resolve_daily_sheet_limit(db, settings, email)
        reserve_daily_quota(db, uid, total_pages, daily_limit)

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=get_student_data_retention_hours(db))

        results: List[Dict[str, Any]] = []
        failures: List[Dict[str, Any]] = []
        page_count = 0

        try:
            # read_bytes yields one grayscale image per page (a single image = 1).
            for page_index, gray in enumerate(
                pdfio.read_bytes(image_bytes, filename="upload")
            ):
                page_count += 1
                try:
                    # 每一页都带有专属二维码，逐页验证。
                    verify_exam_qr_payload(
                        decode_qr_payload_from_image(gray),
                        exam_data,
                        exam_id,
                        uid,
                    )
                    question_count = int(exam_data.get("questionCount") or 0) or None
                    recognized = recognize_sheet_image(
                        image_bytes,
                        template_id,
                        option_count,
                        id_digits,
                        page_index=page_index,
                        gray_image=gray,
                        question_count=question_count,
                    )
                    results.append(
                        _grade_and_store_exam_result(
                            db,
                            exam_id,
                            exam_data,
                            uid,
                            recognized,
                            standard_answers,
                            option_count,
                            page_index,
                            now,
                            expires_at,
                        )
                    )
                except (https_fn.HttpsError, ValueError) as page_error:
                    # 单页失败不中断整批，记录后可继续处理其余页面。
                    logger.warning(
                        f"recognizeExamSheet: page {page_index} failed: "
                        f"{_error_text(page_error)}"
                    )
                    failures.append({
                        "pageIndex": page_index,
                        "error": _error_text(page_error),
                    })
        except ValueError as read_error:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                f"无法读取上传档案: {read_error}"
            )

        if page_count == 0:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "上传档案没有可识别的页面"
            )

        if not results:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
                failures[0]["error"] if failures else "识别失败",
            )

        first = results[0]
        return {
            "success": True,
            "data": {
                # Single-result fields kept for backward compatibility.
                "resultId": first["resultId"],
                "studentId": first["studentId"],
                "correctCount": first["correctCount"],
                "wrongCount": first["wrongCount"],
                "blankCount": first["blankCount"],
                "score": first["score"],
                "expiresAt": expires_at.isoformat() + "Z",
                # Multi-page batch summary.
                "pageCount": page_count,
                "recognizedCount": len(results),
                "failedCount": len(failures),
                "results": results,
                "failures": failures,
            },
        }
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in recognizeExamSheet: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**CALLABLE_OPTIONS)
def getExamResults(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """Get non-expired recognition results for one exam."""
    try:
        uid, role, org_id = require_auth(req)
        exam_id = (req.data or {}).get("examId")
        if not exam_id:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "examId is required"
            )

        db = get_db()
        verify_exam_ownership(db, exam_id, uid, role)
        now = datetime.now(timezone.utc)

        docs = db.collection("examResults").where("examId", "==", exam_id).stream()
        results = []
        for doc in docs:
            data = doc.to_dict() or {}
            expires_at = to_utc_aware(data.get("expiresAt"))
            if expires_at and expires_at < now:
                continue
            results.append({
                "resultId": doc.id,
                "studentId": data.get("studentId"),
                "pageIndex": data.get("pageIndex"),
                "correctCount": data.get("correctCount"),
                "wrongCount": data.get("wrongCount"),
                "blankCount": data.get("blankCount"),
                "score": data.get("score"),
                "createdAt": data.get("createdAt"),
                "expiresAt": expires_at,
            })

        results.sort(
            key=lambda item: item.get("createdAt").timestamp()
            if hasattr(item.get("createdAt"), "timestamp") else 0,
            reverse=True,
        )
        return {"success": True, "data": {"results": results}}
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in getExamResults: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**CALLABLE_OPTIONS)
def downloadExamSheetPdf(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """Generate a sheet PDF on demand with exam name printed in header."""
    try:
        uid, role, org_id = require_auth(req)
        exam_id = (req.data or {}).get("examId")
        if not exam_id:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "examId is required"
            )

        db = get_db()
        exam_data, _ = verify_exam_ownership(db, exam_id, uid, role)

        _ensure_import_path()
        from sheetgen.builder import generate_pdf

        template_id = exam_data.get("templateId")
        option_count = int(exam_data.get("optionCount") or 5)
        id_digits = int(exam_data.get("idDigits") or 5)
        layout = load_layout_for_exam(template_id, option_count, id_digits)

        school_name = "OfficeOMR"
        if exam_data.get("orgId"):
            org_doc = db.collection("orgs").document(exam_data["orgId"]).get()
            if org_doc.exists:
                school_name = (org_doc.to_dict() or {}).get("name") or school_name

        exam_name = exam_data.get("examName") or "未命名试卷"
        subject_name = exam_data.get("scopeCustom") or exam_data.get("examScope") or "考试"
        qr_data = build_exam_qr_payload(
            exam_id=exam_id,
            uid=str(exam_data.get("uid") or uid),
            template_id=str(template_id),
            option_count=option_count,
            question_count=int(exam_data.get("questionCount") or 0),
        )

        question_count = int(exam_data.get("questionCount") or 0)
        pdf_bytes = generate_pdf(
            layout=layout,
            school_name=school_name,
            exam_name=exam_name,
            subject_name=subject_name,
            qr_data=qr_data,
            question_count=question_count if question_count > 0 else None,
        )

        safe_exam_name = "".join(ch for ch in exam_name if ch.isalnum() or ch in ("-", "_"))
        if not safe_exam_name:
            safe_exam_name = "exam"
        filename = f"{safe_exam_name}-{template_id}.pdf"

        return {
            "success": True,
            "data": {
                "fileName": filename,
                "templateId": template_id,
                "pdfBase64": base64.b64encode(pdf_bytes).decode("ascii"),
            },
        }
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in downloadExamSheetPdf: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


# ========== M7 CALLABLE FUNCTIONS ==========

@https_fn.on_call(**CALLABLE_OPTIONS)
def createExam(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """Create a new exam (job) owned by the calling teacher.

    Request data:
    {
        'examName': '2026 November Monthly Test',
        'subject': 'Math',            # optional
        'template': 'T100-A4',        # friendly name or layout id
        'questionCount': 100          # optional, defaults per template
    }
    """
    try:
        uid, role, org_id = require_auth(req)
        params = req.data or {}

        exam_name = (params.get("examName") or "").strip()
        if not exam_name:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "Missing required field: examName"
            )

        template_id = resolve_template_id(params.get("template"))
        question_count = params.get("questionCount")
        if not isinstance(question_count, int) or question_count <= 0:
            question_count = TEMPLATE_QUESTION_COUNT.get(template_id, 100)

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=get_student_data_retention_hours(db))

        job_ref = get_db().collection("jobs").document()
        job_ref.set({
            "uid": uid,
            "createdBy": uid,
            "orgId": org_id,
            "examName": exam_name,
            "subject": params.get("subject"),
            "templateId": template_id,
            "template": template_id,
            "questionCount": question_count,
            "status": "created",
            "createdAt": now,
            "expiresAt": expires_at,
        })

        logger.info(f"Created exam job {job_ref.id} for {uid} ({template_id})")

        return {
            "success": True,
            "data": {
                "jobId": job_ref.id,
                "examName": exam_name,
                "template": template_id,
                "questionCount": question_count,
                "orgId": org_id,
            }
        }

    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in createExam: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**CALLABLE_OPTIONS)
def uploadAnswerKeyByImage(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """
    Upload answer key by scanning standard answer card.
    
    Flow:
    1. Teacher prints blank answer sheet template
    2. Teacher fills in correct answers manually
    3. Teacher scans the filled sheet (PDF/JPG/PNG)
    4. System calls omr_core.recognize_sheet() to extract answers
    5. Answers stored in jobs/{jobId}.answerKey and frozen
    
    Request data:
    {
        'jobId': 'job_ABC123',
        'imageData': 'base64-encoded image',
        'template': 'T100-A4' | 'T060-A4' | 'T040-A4'
    }
    
    Returns:
    {
        'success': True,
        'data': {
            'answerKey': ['A','C','B',...],
            'source': 'scanned',
            'uploadedAt': ISO timestamp,
            'count': 100,
            'frozen': False
        }
    }
    """
    try:
        # Verify authentication
        uid, role, org_id = require_auth(req)
        
        # Get request data
        job_id = req.data.get("jobId")
        image_data = req.data.get("imageData") or req.data.get("imageBytes")
        template = req.data.get("template", "T100-A4")
        
        if not job_id or not image_data:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "Missing required fields: jobId, imageData"
            )
        
        db = get_db()
        
        # Verify job ownership
        job_data = verify_job_ownership(db, job_id, uid, role)
        
        # Check if answer key already exists
        if "answerKey" in job_data and job_data["answerKey"].get("frozen"):
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
                "Answer key for this job is already frozen and cannot be modified"
            )
        
        # Run the OMR pipeline on the scanned answer card
        image_bytes = decode_base64_image(image_data)
        recognized = recognize_sheet_image(image_bytes, template)

        if recognized["status"] == "failed":
            detail = recognized.get("error") or {}
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                f"Recognition failed: {detail.get('code', 'UNKNOWN')} - "
                f"{detail.get('message', '')}"
            )
        
        recognized_answers = recognized["answers"]
        confidence_scores = recognized["confidences"]
        
        if not recognized_answers:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "Failed to recognize answers from image. Please try another image or use manual input."
            )
        
        # Store answer key in Firestore
        now = datetime.now(timezone.utc)
        answer_key = {
            "answers": recognized_answers,
            "confidence": confidence_scores,
            "source": AnswerKeySource.SCANNED.value,
            "template": template,
            "uploadedAt": now,
            "frozen": False
        }
        
        db.collection("jobs").document(job_id).update({
            "answerKey": answer_key,
            "lastModified": now
        })
        
        logger.info(f"Answer key uploaded for job {job_id} by {uid} (scanned)")
        
        return {
            "success": True,
            "data": {
                "answerKey": recognized_answers,
                "source": "scanned",
                "uploadedAt": now.isoformat() + "Z",
                "count": len(recognized_answers),
                "frozen": False
            }
        }
        
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in uploadAnswerKeyByImage: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**CALLABLE_OPTIONS)
def uploadAnswerKeyManually(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """
    Upload answer key by manual input.
    
    Request data:
    {
        'jobId': 'job_ABC123',
        'examName': 'Math Exam November 2026',
        'template': 'T100-A4',
        'answers': ['A', 'B', 'C', 'A', ...]  # Array of answer choices
    }
    
    Returns:
    {
        'success': True,
        'data': {
            'answerKey': ['A','B','C',...],
            'source': 'manual',
            'uploadedAt': ISO timestamp,
            'count': 100,
            'frozen': False
        }
    }
    """
    try:
        # Verify authentication
        uid, role, org_id = require_auth(req)
        
        # Get request data
        job_id = req.data.get("jobId")
        exam_name = req.data.get("examName", "Untitled")
        template = req.data.get("template", "T100-A4")
        answers = req.data.get("answers", [])
        
        if not job_id or not answers:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "Missing required fields: jobId, answers"
            )
        
        # Validate answer format
        if not isinstance(answers, list) or len(answers) == 0:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "Answers must be a non-empty array"
            )
        
        if len(answers) > MAX_ANSWER_KEY_SIZE:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                f"Too many answers (max {MAX_ANSWER_KEY_SIZE})"
            )
        
        # Validate each answer
        for i, ans in enumerate(answers):
            if not isinstance(ans, str) or not ans.strip():
                raise https_fn.HttpsError(
                    https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                    f"Answer {i} is invalid or empty"
                )
        
        # Normalize answers (uppercase, trim)
        normalized_answers = [ans.strip().upper() for ans in answers]
        
        db = get_db()
        
        # Verify job ownership
        job_data = verify_job_ownership(db, job_id, uid, role)
        
        # Check if answer key already exists
        if "answerKey" in job_data and job_data["answerKey"].get("frozen"):
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
                "Answer key for this job is already frozen and cannot be modified"
            )
        
        # Store answer key in Firestore
        now = datetime.now(timezone.utc)
        answer_key = {
            "answers": normalized_answers,
            "source": AnswerKeySource.MANUAL.value,
            "examName": exam_name,
            "template": template,
            "uploadedAt": now,
            "frozen": False,
            "uploadedBy": uid
        }
        
        db.collection("jobs").document(job_id).update({
            "answerKey": answer_key,
            "examName": exam_name,
            "lastModified": now
        })
        
        logger.info(f"Answer key uploaded for job {job_id} by {uid} (manual)")
        
        return {
            "success": True,
            "data": {
                "answerKey": normalized_answers,
                "source": "manual",
                "uploadedAt": now.isoformat() + "Z",
                "count": len(normalized_answers),
                "frozen": False
            }
        }
        
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in uploadAnswerKeyManually: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**CALLABLE_OPTIONS)
def getAnswerKey(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """
    Retrieve the answer key for a job.
    
    Request data:
    {
        'jobId': 'job_ABC123'
    }
    
    Returns:
    {
        'success': True,
        'data': {
            'answers': ['A', 'B', 'C', ...],
            'source': 'manual' | 'scanned',
            'uploadedAt': ISO timestamp,
            'frozen': Boolean,
            'template': 'T100-A4'
        }
    }
    """
    try:
        # Verify authentication
        uid, role, org_id = require_auth(req)
        
        job_id = req.data.get("jobId")
        if not job_id:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "Missing required field: jobId"
            )
        
        db = get_db()
        
        # Verify job ownership
        job_data = verify_job_ownership(db, job_id, uid, role)
        
        answer_key = job_data.get("answerKey")
        if not answer_key:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.NOT_FOUND,
                "No answer key found for this job"
            )
        
        return {
            "success": True,
            "data": {
                "answers": answer_key.get("answers", []),
                "source": answer_key.get("source"),
                "uploadedAt": answer_key.get("uploadedAt", "").isoformat() if hasattr(answer_key.get("uploadedAt"), "isoformat") else str(answer_key.get("uploadedAt")),
                "frozen": answer_key.get("frozen", False),
                "template": answer_key.get("template"),
                "examName": answer_key.get("examName")
            }
        }
        
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in getAnswerKey: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**CALLABLE_OPTIONS)
def recognizeAndGradeSheet(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """
    Recognize a student answer sheet and grade it against the answer key.
    
    Request data:
    {
        'jobId': 'job_ABC123',
        'sheetImage': 'base64-encoded image',
        'template': 'T100-A4',
        'studentId': 'student_123'  # optional, from OMR
    }
    
    Returns:
    {
        'success': True,
        'data': {
            'studentId': 'student_123',
            'correctCount': 87,
            'wrongCount': 10,
            'blankCount': 3,
            'score': 3.48,
            'correctness': ['correct', 'wrong', ...],
            'uploadedAt': ISO timestamp,
            'expiresAt': ISO timestamp (24 hours later)
        }
    }
    """
    try:
        # Verify authentication
        uid, role, org_id = require_auth(req)
        
        job_id = req.data.get("jobId")
        sheet_image = req.data.get("sheetImage") or req.data.get("imageData")
        template = req.data.get("template", "T100-A4")
        student_id = req.data.get("studentId", "unknown")
        
        if not job_id or not sheet_image:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "Missing required fields: jobId, sheetImage"
            )
        
        db = get_db()
        
        # Verify job ownership
        job_data = verify_job_ownership(db, job_id, uid, role)
        
        # Get answer key
        answer_key = job_data.get("answerKey")
        if not answer_key:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
                "Answer key not found. Please upload answer key first."
            )
        
        standard_answers = answer_key.get("answers", [])
        
        # Get exam details to retrieve question count
        exam_id = job_data.get("examId")
        exam_data = {}
        if exam_id:
            exam_ref = db.collection("exams").document(exam_id).get()
            if exam_ref.exists:
                exam_data = exam_ref.to_dict() or {}
        
        # Run the OMR pipeline on the scanned student sheet
        image_bytes = decode_base64_image(sheet_image)
        question_count = int(exam_data.get("questionCount") or 0) or None
        recognized = recognize_sheet_image(image_bytes, template, question_count=question_count)

        if recognized["status"] == "failed":
            detail = recognized.get("error") or {}
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                f"Recognition failed: {detail.get('code', 'UNKNOWN')} - "
                f"{detail.get('message', '')}"
            )

        student_answers = recognized["answers"]

        # Prefer the student id recognised from the sheet itself
        if recognized.get("studentId"):
            student_id = recognized["studentId"]

        # Answer key and sheet must contain the same number of questions
        if len(student_answers) != len(standard_answers):
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.FAILED_PRECONDITION,
                f"Question count mismatch: answer key has {len(standard_answers)} "
                f"but the sheet has {len(student_answers)}"
            )
        
        if not student_answers:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "Failed to recognize answers from student sheet"
            )
        
        # Compare answers
        grading_result = compare_answers(student_answers, standard_answers)
        
        # Freeze answer key after first submission
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=get_student_data_retention_hours(db))
        
        # Store result in Firestore
        result_data = {
            "studentId": student_id,
            "correctCount": grading_result["correct_count"],
            "wrongCount": grading_result["wrong_count"],
            "blankCount": grading_result["unanswered_count"],
            "score": grading_result["score"],
            "correctness": grading_result["correctness"],
            "uploadedAt": now,
            "expiresAt": expires_at,
            "recognizedAt": now
        }
        
        # Add to results array
        db.collection("jobs").document(job_id).update({
            "result": {
                "sheets": firestore.ArrayUnion([result_data])
            },
            "answerKey.frozen": True,  # Freeze answer key
            "lastModified": now
        })
        
        logger.info(f"Sheet recognized and graded for job {job_id}: score={grading_result['score']}")
        
        return {
            "success": True,
            "data": result_data
        }
        
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in recognizeAndGradeSheet: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**CALLABLE_OPTIONS)
def batchRecognizeSheets(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """
    Batch recognize multiple student sheets.
    
    Request data:
    {
        'jobId': 'job_ABC123',
        'sheetImages': ['base64_1', 'base64_2', ...],
        'template': 'T100-A4'
    }
    
    Returns:
    {
        'success': True,
        'data': {
            'total': 10,
            'processed': 10,
            'failed': 0,
            'results': [...]
        }
    }
    """
    try:
        # Verify authentication
        uid, role, org_id = require_auth(req)
        
        job_id = req.data.get("jobId")
        sheet_images = (req.data.get("sheetImages")
                        or req.data.get("imageDataList")
                        or req.data.get("imageBytesList")
                        or [])
        template = req.data.get("template", "T100-A4")
        
        if not job_id or not sheet_images:
            raise https_fn.HttpsError(
                https_fn.FunctionsErrorCode.INVALID_ARGUMENT,
                "Missing required fields: jobId, sheetImages"
            )
        
        db = get_db()
        
        # Verify job ownership
        verify_job_ownership(db, job_id, uid, role)
        
        logger.info(f"Batch recognition started for job {job_id}: {len(sheet_images)} sheets")
        
        # TODO: Implement batch recognition
        # For now, return placeholder
        
        return {
            "success": True,
            "data": {
                "total": len(sheet_images),
                "processed": 0,
                "failed": len(sheet_images),
                "results": []
            }
        }
        
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in batchRecognizeSheets: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )


@https_fn.on_call(**CALLABLE_OPTIONS)
def cleanupJobStudentData(req: https_fn.CallableRequest) -> Dict[str, Any]:
    """
    Clean up old student data (results) that have expired.
    
    Called by Cloud Scheduler every hour.
    
    Request data:
    {
        'dryRun': Boolean (optional, default False)
    }
    
    Returns:
    {
        'success': True,
        'data': {
            'jobsCleaned': 5,
            'sheetsDeleted': 23,
            'timestamp': ISO timestamp
        }
    }
    """
    try:
        # This can be called by Cloud Scheduler (service account)
        # or manually by super_admin
        if req.auth:
            uid, role, org_id = require_auth(req)
            if role != "super_admin":
                raise https_fn.HttpsError(
                    https_fn.FunctionsErrorCode.PERMISSION_DENIED,
                    "Only super_admin can trigger cleanup manually"
                )
        
        params = req.data or {}
        dry_run = params.get("dryRun", False)
        
        db = get_db()
        now = datetime.now(timezone.utc)
        
        jobs_cleaned = 0
        sheets_deleted = 0
        exam_results_deleted = 0
        
        # Query all jobs with expired results
        query = db.collection("jobs").where("result.sheets", "!=", None)
        docs = query.stream()
        
        for doc in docs:
            job_data = doc.to_dict()
            sheets = job_data.get("result", {}).get("sheets", [])
            
            if not sheets:
                continue
            
            # Filter out expired sheets
            expired_sheets = [
                s for s in sheets
                if "expiresAt" in s and s["expiresAt"] < now
            ]
            
            if expired_sheets:
                sheets_deleted += len(expired_sheets)
                
                if not dry_run:
                    # Keep only non-expired sheets
                    remaining_sheets = [
                        s for s in sheets
                        if "expiresAt" not in s or s["expiresAt"] >= now
                    ]
                    
                    if remaining_sheets:
                        db.collection("jobs").document(doc.id).update({
                            "result.sheets": remaining_sheets,
                            "lastCleanup": now
                        })
                    else:
                        db.collection("jobs").document(doc.id).update({
                            "result": {},
                            "lastCleanup": now
                        })
                    
                    # Verify answer key still exists (safety check)
                    updated_doc = db.collection("jobs").document(doc.id).get()
                    if updated_doc.exists:
                        updated_data = updated_doc.to_dict()
                        if "answerKey" not in updated_data or not updated_data.get("answerKey"):
                            logger.error(f"CRITICAL: Answer key missing after cleanup for job {doc.id}")
                    
                    jobs_cleaned += 1
        
        # Cleanup new examResults collection
        result_docs = db.collection("examResults").where("expiresAt", "<", now).stream()
        for result_doc in result_docs:
            exam_results_deleted += 1
            if not dry_run:
                result_doc.reference.delete()

        logger.info(
            f"Cleanup complete: {jobs_cleaned} jobs, {sheets_deleted} sheets deleted, "
            f"{exam_results_deleted} examResults deleted"
        )
        
        return {
            "success": True,
            "data": {
                "jobsCleaned": jobs_cleaned,
                "sheetsDeleted": sheets_deleted,
                "examResultsDeleted": exam_results_deleted,
                "timestamp": now.isoformat() + "Z",
                "dryRun": dry_run
            }
        }
        
    except https_fn.HttpsError:
        raise
    except Exception as e:
        logger.error(f"Error in cleanupJobStudentData: {e}")
        raise https_fn.HttpsError(
            https_fn.FunctionsErrorCode.INTERNAL,
            f"Internal error: {str(e)}"
        )
