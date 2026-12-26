"""Unit tests for the upload guardrails on recognizeExamSheet (PLAN.md §9.4).

Covers the settings-driven file-size / page-count limits and the daily quota,
which is charged by *pages* before processing starts.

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
_spec = importlib.util.spec_from_file_location("callables_m7_quota_under_test", _CALLABLES_PATH)
callables_m7 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(callables_m7)


# ========== Fake Firestore ==========

class _FakeSnapshot:
    def __init__(self, data):
        self._data = data
        self.exists = data is not None

    def to_dict(self):
        return self._data


class _FakeDocRef:
    def __init__(self, store, key, doc_id):
        self._store = store
        self._key = key
        self.id = doc_id

    def get(self, transaction=None):
        return _FakeSnapshot(self._store.get(self._key))

    def set(self, data, merge=False):
        current = dict(self._store.get(self._key) or {})
        for key, value in data.items():
            if merge and isinstance(value, dict) and isinstance(current.get(key), dict):
                current[key] = {**current[key], **value}
            else:
                current[key] = value
        self._store[self._key] = current


class _FakeCollection:
    def __init__(self, store, name):
        self._store = store
        self._name = name

    def document(self, doc_id=None):
        if doc_id is None:
            _FakeCollection._auto_id += 1
            doc_id = f"auto-{_FakeCollection._auto_id}"
        return _FakeDocRef(self._store, (self._name, doc_id), doc_id)

    _auto_id = 0


class _FakeTransaction:
    def __init__(self, store):
        self._store = store

    def set(self, ref, data, merge=False):
        ref.set(data, merge=merge)


class _FakeDB:
    def __init__(self, docs=None):
        self.docs = dict(docs or {})

    def collection(self, name):
        return _FakeCollection(self.docs, name)

    def transaction(self):
        return _FakeTransaction(self.docs)


class _FakeFirestore:
    """Stand-in for firebase_admin.firestore, only for the transactional decorator."""

    @staticmethod
    def transactional(func):
        def wrapper(transaction):
            return func(transaction)

        return wrapper


class _FakePdfio:
    """Stands in for omr_core.pdfio (page count + per-page images)."""

    def __init__(self, pages):
        self.pages = pages

    def count_pages(self, data, filename="unknown"):
        return len(self.pages)

    def read_bytes(self, data, filename="unknown"):
        yield from self.pages


def _make_request(data=None):
    return SimpleNamespace(auth=None, data=data or {})


def _invoke(fn, req):
    target = fn
    while hasattr(target, "__wrapped__"):
        target = target.__wrapped__
    return target(req)


QUESTION_COUNT = 5
EXAM_DATA = {
    "templateId": "T060-A4-v1",
    "optionCount": 5,
    "idDigits": 5,
    "questionCount": QUESTION_COUNT,
    "orgId": "org-1",
    "status": "answer_ready",
    "answerKey": {"answers": ["A"] * QUESTION_COUNT},
}


def _patch_exam(monkeypatch, fake_db):
    """Patch everything except the guardrails under test."""
    monkeypatch.setattr(callables_m7, "get_db", lambda: fake_db)
    monkeypatch.setattr(
        callables_m7, "require_auth",
        lambda req: ("uid-1", "teacher", "org-1"),
    )
    monkeypatch.setattr(
        callables_m7, "verify_exam_ownership",
        lambda db, exam_id, uid, role: (EXAM_DATA, None),
    )
    monkeypatch.setattr(callables_m7, "get_student_data_retention_hours", lambda db: 24)
    monkeypatch.setattr(callables_m7, "decode_qr_payload_from_image", lambda gray: "OEX1|examId=exam-1")
    monkeypatch.setattr(callables_m7, "verify_exam_qr_payload", lambda *a, **k: None)
    monkeypatch.setattr(callables_m7, "recognize_sheet_image", lambda *a, **k: {
        "answers": ["A"] * QUESTION_COUNT,
        "confidences": [1.0] * QUESTION_COUNT,
        "status": "ok",
        "error": None,
        "studentId": "12345",
    })


def _b64(payload: bytes) -> str:
    return base64.b64encode(payload).decode()


# ========== Settings helpers ==========

def test_get_positive_int_setting():
    assert callables_m7.get_positive_int_setting({"maxFileMB": 20}, "maxFileMB", 15) == 20
    assert callables_m7.get_positive_int_setting({"maxFileMB": "30"}, "maxFileMB", 15) == 30
    assert callables_m7.get_positive_int_setting({"maxFileMB": 0}, "maxFileMB", 15) == 15
    assert callables_m7.get_positive_int_setting({"maxFileMB": "bad"}, "maxFileMB", 15) == 15
    assert callables_m7.get_positive_int_setting({}, "maxFileMB", 15) == 15


def test_resolve_daily_sheet_limit_global_default():
    settings = {"defaultDailySheetsPerUser": 50}
    db = _FakeDB()
    assert callables_m7.resolve_daily_sheet_limit(db, settings, None) == 50


def test_resolve_daily_sheet_limit_per_teacher_override():
    # allowedUsers key is the lower-cased email.
    db = _FakeDB({("allowedUsers", "t@x.com"): {"dailyQuota": 7}})
    assert callables_m7.resolve_daily_sheet_limit(db, {}, "T@X.com") == 7


# ========== Daily quota ==========

def test_reserve_daily_quota_charges_pages_and_blocks_over_limit(monkeypatch):
    monkeypatch.setattr(callables_m7, "firestore", _FakeFirestore)
    db = _FakeDB()

    assert callables_m7.reserve_daily_quota(db, "uid-1", 3, 10) == 3
    assert callables_m7.reserve_daily_quota(db, "uid-1", 5, 10) == 8
    # A different teacher keeps their own counter.
    assert callables_m7.reserve_daily_quota(db, "uid-2", 2, 10) == 2

    with pytest.raises(callables_m7.https_fn.HttpsError) as excinfo:
        callables_m7.reserve_daily_quota(db, "uid-1", 5, 10)
    assert "QUOTA_EXCEEDED" in str(excinfo.value.message)

    today = callables_m7.datetime.now(callables_m7.MYT).strftime("%Y-%m-%d")
    users = db.docs[("usage", today)]["users"]
    assert users["uid-1"] == 8  # rejected reservation must not be charged
    assert users["uid-2"] == 2


# ========== recognizeExamSheet guardrails ==========

def test_recognize_rejects_oversized_file(monkeypatch):
    monkeypatch.setattr(
        callables_m7, "get_global_settings",
        lambda db: {"maxFileMB": 1, "maxPagesPerUpload": 10},
    )
    _patch_exam(monkeypatch, _FakeDB())

    with pytest.raises(callables_m7.https_fn.HttpsError) as excinfo:
        _invoke(
            callables_m7.recognizeExamSheet,
            _make_request(data={"examId": "exam-1", "imageData": _b64(b"x" * (2 * 1024 * 1024))}),
        )
    assert "maxFileMB" in str(excinfo.value.message)


def test_recognize_rejects_too_many_pages(monkeypatch):
    monkeypatch.setattr(
        callables_m7, "get_global_settings",
        lambda db: {"maxFileMB": 100, "maxPagesPerUpload": 2},
    )
    monkeypatch.setattr(omr_core, "pdfio", _FakePdfio(["p0", "p1", "p2"]))
    _patch_exam(monkeypatch, _FakeDB())

    with pytest.raises(callables_m7.https_fn.HttpsError) as excinfo:
        _invoke(
            callables_m7.recognizeExamSheet,
            _make_request(data={"examId": "exam-1", "imageData": _b64(b"%PDF-1.4 fake")}),
        )
    assert "maxPagesPerUpload" in str(excinfo.value.message)


def test_recognize_charges_quota_by_page_count(monkeypatch):
    monkeypatch.setattr(
        callables_m7, "get_global_settings",
        lambda db: {"maxFileMB": 100, "maxPagesPerUpload": 10},
    )
    monkeypatch.setattr(callables_m7, "resolve_daily_sheet_limit", lambda db, s, e: 100)
    charged = {}
    monkeypatch.setattr(
        callables_m7, "reserve_daily_quota",
        lambda db, uid, pages, limit: charged.update(uid=uid, pages=pages, limit=limit) or pages,
    )
    monkeypatch.setattr(omr_core, "pdfio", _FakePdfio(["p0", "p1", "p2"]))
    _patch_exam(monkeypatch, _FakeDB())

    response = _invoke(
        callables_m7.recognizeExamSheet,
        _make_request(data={"examId": "exam-1", "imageData": _b64(b"%PDF-1.4 fake")}),
    )

    assert charged == {"uid": "uid-1", "pages": 3, "limit": 100}
    assert response["data"]["pageCount"] == 3
    assert response["data"]["recognizedCount"] == 3
