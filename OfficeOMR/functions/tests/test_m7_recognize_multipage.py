"""Unit tests for recognizeExamSheet multi-page (scanner batch) support.

A scanned PDF may contain one sheet per page (continuous scanning). The callable
must recognise, grade and store one `examResults` document per page, so the number
of results equals the number of pages in the uploaded file.

用 importlib 直接加载 functions/callables_m7.py，避免把 functions/ 加进 sys.path
（同步副本 functions/omr_core 会覆盖已安装的 omr_core）。
"""

import importlib.util
import base64
from types import SimpleNamespace
from pathlib import Path

import pytest

import omr_core
import omr_core.pdfio  # noqa: F401 - ensure the attribute exists so tests can patch it

_CALLABLES_PATH = Path(__file__).resolve().parents[1] / "callables_m7.py"
_spec = importlib.util.spec_from_file_location("callables_m7_under_test", _CALLABLES_PATH)
callables_m7 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(callables_m7)


class _FakeResultRef:
    def __init__(self, doc_id):
        self.id = doc_id
        self.data = None

    def set(self, data):
        self.data = data


class _FakeDB:
    """Minimal Firestore stand-in supporting db.collection(n).document().set()."""

    def __init__(self):
        self.saved = []
        self._counter = 0

    def collection(self, name):
        self.last_collection = name
        return self

    def document(self, doc_id=None):
        self._counter += 1
        ref = _FakeResultRef(doc_id or f"res-{self._counter}")
        self.saved.append(ref)
        return ref


class _FakePdfio:
    """Stands in for omr_core.pdfio: page count + yields the per-page images."""

    def __init__(self, pages):
        self.pages = pages

    def count_pages(self, data, filename="unknown"):
        return len(self.pages)

    def read_bytes(self, data, filename="unknown"):
        yield from self.pages


def _make_callable_request(data=None):
    return SimpleNamespace(auth=None, data=data or {})


def _invoke_callable(fn, req):
    target = fn
    while hasattr(target, "__wrapped__"):
        target = target.__wrapped__
    return target(req)


QUESTION_COUNT = 5


def _exam_data():
    return {
        "templateId": "T060-A4-v1",
        "optionCount": 5,
        "idDigits": 5,
        "questionCount": QUESTION_COUNT,
        "orgId": "org-1",
        "status": "answer_ready",
        "answerKey": {"answers": ["A"] * QUESTION_COUNT},
    }


def _ok_result(page_index):
    return {
        "answers": ["A"] * QUESTION_COUNT,
        "confidences": [1.0] * QUESTION_COUNT,
        "status": "ok",
        "error": None,
        "studentId": f"1000{page_index}",
    }


def _patch_common(monkeypatch, fake_db, pages):
    monkeypatch.setattr(callables_m7, "get_db", lambda: fake_db)
    monkeypatch.setattr(
        callables_m7, "require_auth", lambda req: ("uid-1", "teacher", "org-1")
    )
    monkeypatch.setattr(
        callables_m7,
        "verify_exam_ownership",
        lambda db, exam_id, uid, role: (_exam_data(), None),
    )
    monkeypatch.setattr(callables_m7, "get_student_data_retention_hours", lambda db: 24)
    monkeypatch.setattr(
        callables_m7, "decode_qr_payload_from_image", lambda gray: "OEX1|examId=exam-1"
    )
    monkeypatch.setattr(callables_m7, "verify_exam_qr_payload", lambda *a, **k: None)
    # These tests focus on per-page processing, so use generous limits and skip
    # the daily-quota Firestore transaction (covered by test_m7_quota_and_limits).
    monkeypatch.setattr(
        callables_m7,
        "get_global_settings",
        lambda db: {"maxFileMB": 100, "maxPagesPerUpload": 100},
    )
    monkeypatch.setattr(
        callables_m7, "reserve_daily_quota", lambda db, uid, pages, limit: pages
    )
    # The callable does `from omr_core import pdfio` at call time, so patch the
    # attribute on the omr_core module (the one already cached in sys.modules).
    monkeypatch.setattr(omr_core, "pdfio", _FakePdfio(pages))


def _pdf_image_data():
    return base64.b64encode(b"%PDF-1.4 fake").decode()


def test_recognize_exam_sheet_processes_every_page(monkeypatch):
    pages = ["page-0", "page-1", "page-2"]
    fake_db = _FakeDB()
    _patch_common(monkeypatch, fake_db, pages)

    seen = {}

    def fake_recognize(
        image_bytes, template, option_count=None, id_digits=5, page_index=0, gray_image=None
    ):
        seen[page_index] = gray_image
        return _ok_result(page_index)

    monkeypatch.setattr(callables_m7, "recognize_sheet_image", fake_recognize)

    response = _invoke_callable(
        callables_m7.recognizeExamSheet,
        _make_callable_request(data={"examId": "exam-1", "imageData": _pdf_image_data()}),
    )

    assert response["success"] is True
    data = response["data"]
    assert data["pageCount"] == len(pages)
    assert data["recognizedCount"] == len(pages)
    assert data["failedCount"] == 0
    assert len(data["results"]) == len(pages)
    assert len(fake_db.saved) == len(pages)
    # One examResults doc per page, each tagged with its page index.
    assert [ref.data["pageIndex"] for ref in fake_db.saved] == [0, 1, 2]
    assert [row["pageIndex"] for row in data["results"]] == [0, 1, 2]
    # Each page's decoded image was forwarded to the recogniser.
    assert seen == {0: "page-0", 1: "page-1", 2: "page-2"}
    # Backward-compatible single-result fields describe the first page.
    assert data["studentId"] == "10000"
    assert data["resultId"] == "res-1"


def test_recognize_exam_sheet_single_image_yields_one_result(monkeypatch):
    pages = ["only-page"]
    fake_db = _FakeDB()
    _patch_common(monkeypatch, fake_db, pages)

    monkeypatch.setattr(
        callables_m7, "recognize_sheet_image", lambda *a, **k: _ok_result(0)
    )

    response = _invoke_callable(
        callables_m7.recognizeExamSheet,
        _make_callable_request(data={"examId": "exam-1", "imageData": _pdf_image_data()}),
    )

    assert response["data"]["pageCount"] == 1
    assert response["data"]["recognizedCount"] == 1
    assert len(response["data"]["results"]) == 1
    assert len(fake_db.saved) == 1


def test_recognize_exam_sheet_keeps_going_when_one_page_fails(monkeypatch):
    pages = ["page-0", "page-1", "page-2"]
    fake_db = _FakeDB()
    _patch_common(monkeypatch, fake_db, pages)

    def fake_recognize(
        image_bytes, template, option_count=None, id_digits=5, page_index=0, gray_image=None
    ):
        if page_index == 1:
            return {
                "answers": [],
                "confidences": [],
                "status": "failed",
                "error": {"code": "FIDUCIAL_NOT_FOUND", "message": "no fiducials"},
                "studentId": None,
            }
        return _ok_result(page_index)

    monkeypatch.setattr(callables_m7, "recognize_sheet_image", fake_recognize)

    response = _invoke_callable(
        callables_m7.recognizeExamSheet,
        _make_callable_request(data={"examId": "exam-1", "imageData": _pdf_image_data()}),
    )

    data = response["data"]
    assert data["pageCount"] == 3
    assert data["recognizedCount"] == 2
    assert data["failedCount"] == 1
    assert data["failures"][0]["pageIndex"] == 1
    assert "FIDUCIAL_NOT_FOUND" in data["failures"][0]["error"]
    # Only the two good pages were persisted.
    assert [ref.data["pageIndex"] for ref in fake_db.saved] == [0, 2]


def test_recognize_exam_sheet_raises_when_no_page_succeeds(monkeypatch):
    pages = ["page-0", "page-1"]
    fake_db = _FakeDB()
    _patch_common(monkeypatch, fake_db, pages)

    monkeypatch.setattr(
        callables_m7,
        "recognize_sheet_image",
        lambda *a, **k: {
            "answers": [],
            "confidences": [],
            "status": "failed",
            "error": {"code": "WARP_FAILED", "message": "bad warp"},
            "studentId": None,
        },
    )

    with pytest.raises(callables_m7.https_fn.HttpsError) as excinfo:
        _invoke_callable(
            callables_m7.recognizeExamSheet,
            _make_callable_request(data={"examId": "exam-1", "imageData": _pdf_image_data()}),
        )

    assert "WARP_FAILED" in str(excinfo.value.message)
    assert fake_db.saved == []
