import importlib.util
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from pathlib import Path

import pytest

# 用 importlib 直接加载 functions/callables_m7.py，避免把 functions/ 加进
# sys.path（同步副本 functions/omr_core 会覆盖已安装的 omr_core）。
_CALLABLES_PATH = Path(__file__).resolve().parents[1] / "callables_m7.py"
_spec = importlib.util.spec_from_file_location("callables_m7_under_test", _CALLABLES_PATH)
callables_m7 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(callables_m7)


class _FakeDoc:
    def __init__(self, doc_id, data):
        self.id = doc_id
        self._data = data
        self.reference = SimpleNamespace(delete=self._delete)
        self.deleted = False

    def to_dict(self):
        return self._data

    def _delete(self):
        self.deleted = True


class _FakeReadDoc:
    def __init__(self, data, exists=True):
        self._data = data
        self.exists = exists

    def to_dict(self):
        return self._data


class _FakeCollection:
    def __init__(self, db, name):
        self._db = db
        self._name = name

    def document(self, doc_id):
        return _FakeDocumentRef(self._db, self._name, doc_id)

    def where(self, field, op, value):
        return _FakeQuery(self._db, self._name, field, op, value)


class _FakeDocumentRef:
    def __init__(self, db, collection, doc_id):
        self._db = db
        self._collection = collection
        self._doc_id = doc_id

    def get(self):
        data = self._db.docs.get((self._collection, self._doc_id))
        return _FakeReadDoc(data, exists=data is not None)

    def update(self, payload):
        current = dict(self._db.docs[(self._collection, self._doc_id)])
        if "result.sheets" in payload:
            current.setdefault("result", {})
            current["result"]["sheets"] = payload["result.sheets"]
        if "result" in payload:
            current["result"] = payload["result"]
        if "lastCleanup" in payload:
            current["lastCleanup"] = payload["lastCleanup"]
        self._db.docs[(self._collection, self._doc_id)] = current
        self._db.updates.append((self._collection, self._doc_id, payload))


class _FakeQuery:
    def __init__(self, db, collection, field, op, value):
        self._db = db
        self._collection = collection
        self._field = field
        self._op = op
        self._value = value

    def stream(self):
        out = []
        if self._collection == "jobs":
            for (col, doc_id), data in self._db.docs.items():
                if col != "jobs":
                    continue
                if self._field == "result.sheets" and self._op == "!=" and data.get("result", {}).get("sheets") is not None:
                    out.append(_FakeDoc(doc_id, data))
        elif self._collection == "examResults":
            for doc in self._db.exam_results:
                expires_at = doc.to_dict().get("expiresAt")
                if self._field == "expiresAt" and self._op == "<" and expires_at < self._value:
                    out.append(doc)
        return out


class _FakeDB:
    def __init__(self, settings, jobs, exam_results):
        self.docs = {}
        self.updates = []
        for doc_id, data in settings.items():
            self.docs[("settings", doc_id)] = data
        for doc_id, data in jobs.items():
            self.docs[("jobs", doc_id)] = data
        self.exam_results = exam_results

    def collection(self, name):
        return _FakeCollection(self, name)


def _make_callable_request(data=None):
    return SimpleNamespace(auth=None, data=data or {})


def _invoke_callable(fn, req):
    target = fn
    while hasattr(target, "__wrapped__"):
        target = target.__wrapped__
    return target(req)


def test_get_student_data_retention_hours_from_settings():
    db = _FakeDB(
        settings={"global": {"studentDataRetentionHours": 36}},
        jobs={},
        exam_results=[],
    )
    assert callables_m7.get_student_data_retention_hours(db) == 36


def test_get_student_data_retention_hours_fallback_on_invalid():
    db = _FakeDB(
        settings={"global": {"studentDataRetentionHours": "bad-value"}},
        jobs={},
        exam_results=[],
    )
    assert callables_m7.get_student_data_retention_hours(db) == callables_m7.DEFAULT_STUDENT_DATA_RETENTION_HOURS


def test_cleanup_job_student_data_deletes_only_expired(monkeypatch):
    now = datetime.now(timezone.utc)
    expired = now - timedelta(hours=1)
    future = now + timedelta(hours=1)

    fake_db = _FakeDB(
        settings={"global": {"studentDataRetentionHours": 24}},
        jobs={
            "job-1": {
                "answerKey": {"answers": ["A", "B"]},
                "result": {
                    "sheets": [
                        {"studentId": "s1", "expiresAt": expired},
                        {"studentId": "s2", "expiresAt": future},
                    ]
                },
            }
        },
        exam_results=[
            _FakeDoc("result-expired", {"expiresAt": expired}),
            _FakeDoc("result-future", {"expiresAt": future}),
        ],
    )

    monkeypatch.setattr(callables_m7, "get_db", lambda: fake_db)

    response = _invoke_callable(
        callables_m7.cleanupJobStudentData,
        _make_callable_request(data={"dryRun": False}),
    )

    assert response["success"] is True
    assert response["data"]["jobsCleaned"] == 1
    assert response["data"]["sheetsDeleted"] == 1
    assert response["data"]["examResultsDeleted"] == 1

    updated = fake_db.docs[("jobs", "job-1")]
    assert len(updated["result"]["sheets"]) == 1
    assert updated["result"]["sheets"][0]["studentId"] == "s2"
    assert "answerKey" in updated and updated["answerKey"]["answers"] == ["A", "B"]

    assert fake_db.exam_results[0].deleted is True
    assert fake_db.exam_results[1].deleted is False
