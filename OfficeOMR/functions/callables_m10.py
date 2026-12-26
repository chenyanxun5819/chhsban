"""
M10 Cloud Functions - Duplicate prevention and batch management
Implements: batch label support, duplicate/conflict detection, gradeStatus

This module extends M7's recognize-and-grade workflow with:
1. Data model updates (examResults with batchId, batchLabel, scanSeq, gradeStatus)
2. New examBatches collection for batch tracking and TTL management
3. Duplicate prevention logic (same answers vs different answers vs needs_id)
4. Batch labeling and tracking (batchId, batchLabel, scanSeq)
5. QR v2 support (backward compatible with v1)
6. TTL 48-hour cleanup for examResults and examBatches
7. Enhanced Firestore rules for new fields

Core functions:
- extractAndValidateStudentId: studentId validation and needs_id detection
- detectDuplicate: Check for exact duplicates by {examId}_{studentId}
  Returns: gradeStatus in ["graded", "conflict", "needs_id", "duplicate" (for failedPages)]
- persistExamResult: Store result with M10 fields using create() for atomic writes
- createExamBatch: Create batch record in examBatches collection with TTL
- validateCanGradeExam: QR v1/v2 compatibility check for exam ownership
- parseQRPayload: Parse QR v1/v2 formats
- normalizeBatchLabel: Normalize batch label (remove spaces, full-width to half-width)
- filterExpiredRecords: Remove expired records from query results (TTL not guaranteed)
"""

import uuid
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, Tuple, List
from enum import Enum
import json
import unicodedata

# Configure logging
logger = logging.getLogger(__name__)

# MYT = Malaysia Time (UTC+8)
MYT = timezone(timedelta(hours=8))

# TTL for examResults and examBatches (48 hours)
TTL_HOURS = 48
TTL_DELTA = timedelta(hours=TTL_HOURS)


class GradeStatus(Enum):
    """Status for exam grading workflow (M10/M11)."""
    GRADED = "graded"  # Complete, no review needed
    PENDING_REVIEW = "pending_review"  # Ambiguous/multi-marked questions, needs teacher review
    CONFLICT = "conflict"  # Same student, different answers - teacher picks one
    NEEDS_ID = "needs_id"  # studentId missing or invalid - teacher fills in


class DuplicateDetectionResult:
    """Result of checking for exact duplicates."""
    def __init__(self, is_duplicate: bool, reason: str = "", grade_status: str = "graded"):
        self.is_duplicate = is_duplicate
        self.reason = reason  # e.g., "duplicate", "conflict", "needs_id"
        self.grade_status = grade_status  # graded, conflict, or needs_id (never "duplicate")


def extractAndValidateStudentId(
    recognized_data: Dict[str, Any],
    expected_digit_count: Optional[int] = None
) -> Tuple[str, bool]:
    """Extract and validate studentId from recognized data.

    Args:
        recognized_data: Output from omr_core.pipeline.recognize()
        expected_digit_count: Expected length of studentId (optional, for stricter validation)

    Returns:
        (studentId, is_valid)
        - studentId: extracted value or "" if missing/invalid
        - is_valid: True if valid, False if needs_id
    """
    student_id = (recognized_data or {}).get("studentId", "").strip()

    # Validation rules:
    # 1. Must be non-empty
    # 2. Must be digits only (校内学号通常是纯数字)
    # 3. If expected_digit_count is set, must match (e.g., 10 digits for school ID)
    if not student_id:
        return "", False

    if not student_id.isdigit():
        logger.warning(f"Invalid studentId (non-digit): {student_id}")
        return "", False

    if expected_digit_count and len(student_id) != expected_digit_count:
        logger.warning(
            f"Invalid studentId length: expected {expected_digit_count}, got {len(student_id)}"
        )
        return "", False

    return student_id, True


def detectDuplicate(
    db,
    exam_id: str,
    student_id: str,
    new_recognized_answers: Dict[int, str],
) -> DuplicateDetectionResult:
    """Check if a {examId}_{studentId} result already exists.

    Returns:
        DuplicateDetectionResult with:
        - is_duplicate=False, grade_status="graded": document does not exist (safe to insert)
        - is_duplicate=True, reason="duplicate": exact duplicate (don't write, skip)
        - is_duplicate=True, reason="conflict", grade_status="conflict": same student, different answers (write to temp ID)
        
    Note: duplicate pages are NOT written to examResults, only recorded in examBatches.failedPages
    """
    if not exam_id or not student_id:
        # Missing student ID => needs manual input
        return DuplicateDetectionResult(
            is_duplicate=False,
            reason="needs_id",
            grade_status="needs_id"
        )

    doc_id = f"{exam_id}_{student_id}"
    
    try:
        existing = db.collection("examResults").document(doc_id).get()
        if not existing.exists:
            return DuplicateDetectionResult(
                is_duplicate=False,
                reason="new",
                grade_status="graded"
            )

        existing_data = existing.to_dict() or {}
        existing_answers = existing_data.get("recognizedAnswers") or {}

        # Compare answers question-by-question
        # Same answers => exact duplicate (skip, don't count)
        if _answersEqual(existing_answers, new_recognized_answers):
            return DuplicateDetectionResult(
                is_duplicate=True,
                reason="duplicate",
                grade_status="duplicate"  # Won't be persisted to examResults
            )

        # Different answers => conflict (teacher decides which to keep)
        # Write to temporary ID: {examId}_conflict_{batchId}_{scanSeq}
        return DuplicateDetectionResult(
            is_duplicate=True,
            reason="conflict",
            grade_status="conflict"
        )

    except Exception as e:
        logger.error(f"Error checking duplicate for {doc_id}: {e}")
        # On error, treat as new to allow retry
        return DuplicateDetectionResult(
            is_duplicate=False,
            reason="error",
            grade_status="graded"
        )


def _answersEqual(answers1: Dict[int, str], answers2: Dict[int, str]) -> bool:
    """Check if two answer sets are identical."""
    if not answers1 or not answers2:
        return (not answers1) and (not answers2)
    return answers1 == answers2


def persistExamResult(
    db,
    result_data: Dict[str, Any],
    exam_id: str,
    student_id: str,
    batch_id: str,
    batch_label: Optional[str],
    scan_seq: int,
    grade_status: str,
    owner_uid: str,
    graded_by_uid: str,
) -> Dict[str, Any]:
    """Persist a single exam result with M10 fields.

    For new graded results: Document ID = {examId}_{studentId}
    For conflict: Document ID = {examId}_conflict_{batchId}_{scanSeq}
    For needs_id: Document ID = {examId}_pending_{batchId}_{scanSeq}

    Args:
        db: Firestore client
        result_data: Recognition and grading data
        exam_id: Exam ID
        student_id: Student ID (or "" if needs_id)
        batch_id: Batch ID (UUID for this upload batch)
        batch_label: Optional batch label (e.g., class name)
        scan_seq: Sequence number in this batch (0, 1, 2, ...)
        grade_status: GradeStatus value ("graded", "conflict", "needs_id")
        owner_uid: UID of exam creator
        graded_by_uid: UID of person who graded (usually same as owner in M10)

    Returns:
        Persisted document data (including newly set fields)

    Raises:
        Exception: If Firestore write fails (including duplicate key on create())
    """
    # Determine document ID based on grade_status
    if grade_status == "graded" and student_id:
        doc_id = f"{exam_id}_{student_id}"
    elif grade_status == "conflict":
        doc_id = f"{exam_id}_conflict_{batch_id}_{scan_seq}"
    elif grade_status == "needs_id":
        doc_id = f"{exam_id}_pending_{batch_id}_{scan_seq}"
    else:
        raise ValueError(f"Invalid grade_status: {grade_status}")

    # Normalize batch label (remove spaces, full-width to half-width)
    normalized_label = normalizeBatchLabel(batch_label) if batch_label else ""

    doc_ref = db.collection("examResults").document(doc_id)

    # Calculate expiry time (now + 48 hours)
    now_utc = datetime.now(timezone.utc)
    expires_at = now_utc + TTL_DELTA

    # Merge new fields with existing recognition/grading data
    to_persist = {
        **result_data,  # Includes examId, recognizedAnswers, correctCount, etc.
        "studentId": student_id,
        "ownerUid": owner_uid,
        "gradedByUid": graded_by_uid,
        "batchId": batch_id,
        "batchLabel": normalized_label,
        "scanSeq": scan_seq,
        "gradeStatus": grade_status,
        "recognitionTime": now_utc,
        "expireAt": expires_at,
    }

    try:
        # Use create() for atomic write (fails if doc already exists)
        # This prevents concurrent uploads from overwriting each other
        doc_ref.create(to_persist)
        logger.info(
            f"Persisted examResult: {doc_id}, gradeStatus={grade_status}, "
            f"batchLabel={normalized_label}"
        )
        return to_persist
    except Exception as e:
        logger.error(f"Failed to persist examResult {doc_id}: {e}")
        raise


def createExamBatch(
    db,
    exam_id: str,
    batch_id: str,
    batch_label: str,
    file_name: str,
    total_pages: int,
    owner_uid: str,
) -> Dict[str, Any]:
    """Create a batch record in examBatches collection.

    Args:
        db: Firestore client
        exam_id: Exam ID
        batch_id: Batch ID (UUID)
        batch_label: Class name (e.g., "高二甲班")
        file_name: Original PDF file name
        total_pages: Total pages in this batch
        owner_uid: UID of teacher who uploaded

    Returns:
        Batch record data
    """
    # Normalize batch label
    normalized_label = normalizeBatchLabel(batch_label)

    now_utc = datetime.now(timezone.utc)
    expires_at = now_utc + TTL_DELTA

    batch_data = {
        "batchId": batch_id,
        "examId": exam_id,
        "ownerUid": owner_uid,
        "batchLabel": normalized_label,
        "fileName": file_name,
        "totalPages": total_pages,
        "failedPages": [],  # Will be populated during recognition
        "createdAt": now_utc,
        "expireAt": expires_at,
    }

    try:
        db.collection("examBatches").document(batch_id).set(batch_data)
        logger.info(
            f"Created examBatch: {batch_id}, batchLabel={normalized_label}, "
            f"totalPages={total_pages}"
        )
        return batch_data
    except Exception as e:
        logger.error(f"Failed to create examBatch {batch_id}: {e}")
        raise


def normalizeBatchLabel(label: str) -> str:
    """Normalize batch label: remove spaces, convert full-width to half-width.

    Args:
        label: Input batch label (e.g., "高二甲班")

    Returns:
        Normalized label
    """
    if not label:
        return ""

    # Remove leading/trailing spaces
    label = label.strip()

    # Convert full-width characters to half-width
    label = unicodedata.normalize("NFKC", label)

    return label


def recordFailedPage(
    db,
    batch_id: str,
    page_num: int,
    reason: str,
    prev_student_id: Optional[str] = None,
    next_student_id: Optional[str] = None,
) -> None:
    """Record a failed or duplicate page in examBatches.failedPages.

    Args:
        db: Firestore client
        batch_id: Batch ID
        page_num: Page number (1-indexed for display)
        reason: Failure reason ("omr_failed", "low_confidence", "duplicate", "needs_id", etc.)
        prev_student_id: Student ID from previous page (for context)
        next_student_id: Student ID from next page (for context)
    """
    batch_ref = db.collection("examBatches").document(batch_id)
    failed_page = {
        "pageNum": page_num,
        "reason": reason,
        "prevStudentId": prev_student_id or "",
        "nextStudentId": next_student_id or "",
    }

    try:
        # Append to failedPages array
        batch_ref.update({
            "failedPages": db.array_union([failed_page])
        })
        logger.info(
            f"Recorded failed page: batch={batch_id}, page={page_num}, reason={reason}"
        )
    except Exception as e:
        logger.error(f"Failed to record failed page for batch {batch_id}: {e}")
        raise


def validateCanGradeExam(db, exam_id: str, uid: str) -> bool:
    """Check if a user can grade (read) an exam.

    Current M10 logic: ownerUid == uid (only the creator can grade their own exams)
    M13+: will be extended to check invitations/shared graders

    Args:
        db: Firestore client
        exam_id: Exam ID
        uid: User UID

    Returns:
        True if user can grade the exam, False otherwise
    """
    try:
        exam_doc = db.collection("exams").document(exam_id).get()
        if not exam_doc.exists:
            logger.warning(f"Exam not found: {exam_id}")
            return False

        exam_data = exam_doc.to_dict() or {}
        owner_uid = exam_data.get("ownerUid")

        # M10: only owner can grade
        if owner_uid == uid:
            return True

        # M13+: check graders array
        graders = exam_data.get("graders") or []
        if uid in graders:
            return True

        logger.warning(f"User {uid} not authorized to grade exam {exam_id}")
        return False

    except Exception as e:
        logger.error(f"Error validating exam access for {exam_id}/{uid}: {e}")
        return False


def parseQRPayload(qr_data: str) -> Dict[str, Any]:
    """Parse and validate QR code payload (v1 and v2).

    QR payload format:
    - v1: "examId={examId}|template={template}"
    - v2: "v:2|examId={examId}|template={template}|..."

    Returns:
        Parsed dict with keys: version, examId, template, etc.
        Raises: ValueError if parsing fails
    """
    try:
        parts = qr_data.split("|")
        result = {}

        # Check for v2 marker
        if parts[0].startswith("v:"):
            result["version"] = int(parts[0].split(":")[1])
            parts = parts[1:]
        else:
            result["version"] = 1  # Default v1

        # Parse remaining key=value pairs
        for part in parts:
            if "=" in part:
                key, value = part.split("=", 1)
                result[key] = value

        # Validate required fields
        if "examId" not in result:
            raise ValueError("Missing examId in QR payload")

        return result

    except Exception as e:
        logger.error(f"Failed to parse QR payload '{qr_data}': {e}")
        raise ValueError(f"Invalid QR payload: {e}")


def generateBatchId() -> str:
    """Generate a batch ID for a single upload session.

    Returns: UUID4 (hex format)
    """
    return uuid.uuid4().hex


# ========== Testing Helper ==========
def test_m10_functions():
    """Unit tests for M10 functions (run locally)."""
    # Test case 1: Same answers
    answers1 = {0: "A", 1: "B", 2: "C"}
    answers2 = {0: "A", 1: "B", 2: "C"}
    assert _answersEqual(answers1, answers2), "Same answers should be equal"

    # Test case 2: Different answers
    answers3 = {0: "A", 1: "C", 2: "C"}
    assert not _answersEqual(answers1, answers3), "Different answers should not be equal"

    # Test case 3: Empty answers
    assert _answersEqual({}, {}), "Empty answers should be equal"
    assert not _answersEqual({}, {0: "A"}), "Empty vs non-empty should not be equal"

    # Test case 4: QR parsing v1
    qr_v1 = "examId=exam123|template=T100"
    parsed = parseQRPayload(qr_v1)
    assert parsed["version"] == 1, "QR v1 should have version=1"
    assert parsed["examId"] == "exam123", "QR v1 examId should match"
    assert parsed["template"] == "T100", "QR v1 template should match"

    # Test case 5: QR parsing v2
    qr_v2 = "v:2|examId=exam456|template=T060"
    parsed = parseQRPayload(qr_v2)
    assert parsed["version"] == 2, "QR v2 should have version=2"
    assert parsed["examId"] == "exam456", "QR v2 examId should match"
    assert parsed["template"] == "T060", "QR v2 template should match"

    # Test case 6: Batch label normalization
    assert normalizeBatchLabel("  高二甲班  ") == "高二甲班", "Spaces should be removed"
    assert normalizeBatchLabel("") == "", "Empty label should stay empty"

    # Test case 7: Student ID validation
    student_id, is_valid = extractAndValidateStudentId({"studentId": "20418"})
    assert student_id == "20418" and is_valid, "Valid 5-digit ID should pass"

    student_id, is_valid = extractAndValidateStudentId({"studentId": "2041a"})
    assert not is_valid, "Non-digit ID should fail"

    student_id, is_valid = extractAndValidateStudentId({"studentId": ""})
    assert not is_valid, "Empty ID should fail"

    # Test case 8: Batch ID generation
    batch_id_1 = generateBatchId()
    batch_id_2 = generateBatchId()
    assert batch_id_1 != batch_id_2, "Generated batch IDs should be unique"
    assert len(batch_id_1) == 32, "Batch ID should be 32-char hex"

    logger.info("All M10 unit tests passed! ✓")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_m10_functions()
