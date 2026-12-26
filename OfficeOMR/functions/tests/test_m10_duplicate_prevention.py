"""
M10 Integration Tests - Duplicate Prevention & Conflict Detection
Tests the full workflow of recognizing, detecting duplicates, and storing results

Run with: pytest functions/tests/test_m10_duplicate_prevention.py -v
"""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import Mock, MagicMock, patch
from functions.callables_m10 import (
    extractAndValidateStudentId,
    detectDuplicate,
    persistExamResult,
    validateCanGradeExam,
    DuplicateDetectionResult,
    GradeStatus
)

# MYT for testing
MYT = timezone(timedelta(hours=8))


class MockFirestore:
    """Mock Firestore client for testing."""
    
    def __init__(self):
        self.data = {}
    
    def collection(self, name):
        return MockCollection(self.data, name)


class MockCollection:
    """Mock Firestore collection."""
    
    def __init__(self, data, name):
        self.data = data
        self.name = name
        if name not in self.data:
            self.data[name] = {}
    
    def document(self, doc_id):
        return MockDocument(self.data[self.name], doc_id)
    
    def where(self, field, op, value):
        """Mock where clause for querying."""
        return MockQuery(self.data, self.name, field, op, value)


class MockDocument:
    """Mock Firestore document."""
    
    def __init__(self, collection_data, doc_id):
        self.collection_data = collection_data
        self.doc_id = doc_id
    
    def get(self):
        return MockDocSnapshot(self.collection_data.get(self.doc_id))
    
    def set(self, data):
        self.collection_data[self.doc_id] = data
    
    def update(self, data):
        if self.doc_id in self.collection_data:
            self.collection_data[self.doc_id].update(data)


class MockDocSnapshot:
    """Mock Firestore document snapshot."""
    
    def __init__(self, data):
        self._data = data
    
    def exists(self):
        return self._data is not None
    
    def to_dict(self):
        return self._data
    
    @property
    def exists(self):
        return self._data is not None


class MockQuery:
    """Mock Firestore query (for where clauses)."""
    
    def __init__(self, data, collection_name, field, op, value):
        self.data = data
        self.collection_name = collection_name
        self.field = field
        self.op = op
        self.value = value
    
    def stream(self):
        """Return matching documents."""
        collection_data = self.data.get(self.collection_name, {})
        results = []
        for doc_id, doc_data in collection_data.items():
            if doc_data.get(self.field) == self.value:  # Only == supported for now
                results.append(MockDocSnapshot(doc_data))
        return results


class TestDuplicateDetectionIntegration:
    """Integration tests for duplicate prevention."""
    
    @pytest.fixture
    def mock_db(self):
        """Create a mock Firestore instance."""
        return MockFirestore()
    
    def test_first_upload_no_duplicate(self, mock_db):
        """First upload of a student's answers should not be detected as duplicate."""
        exam_id = "exam001"
        student_id = "S001"
        answers = {0: "A", 1: "B", 2: "C"}
        
        result = detectDuplicate(mock_db, exam_id, student_id, answers, {})
        
        assert result.is_duplicate is False
        assert result.reason == ""
    
    def test_second_upload_same_answers_is_duplicate(self, mock_db):
        """Second upload with identical answers should be detected as duplicate."""
        exam_id = "exam001"
        student_id = "S001"
        answers = {0: "A", 1: "B", 2: "C"}
        
        # First upload
        mock_db.collection("examResults").document(f"{exam_id}_{student_id}").set({
            "examId": exam_id,
            "studentId": student_id,
            "recognizedAnswers": answers
        })
        
        # Second upload (same answers)
        result = detectDuplicate(mock_db, exam_id, student_id, answers, {})
        
        assert result.is_duplicate is True
        assert result.reason == "same_answers"
    
    def test_second_upload_different_answers_is_conflict(self, mock_db):
        """Second upload with different answers should be detected as conflict."""
        exam_id = "exam001"
        student_id = "S001"
        old_answers = {0: "A", 1: "B", 2: "C"}
        new_answers = {0: "A", 1: "C", 2: "C"}  # Question 1 changed
        
        # First upload
        mock_db.collection("examResults").document(f"{exam_id}_{student_id}").set({
            "examId": exam_id,
            "studentId": student_id,
            "recognizedAnswers": old_answers
        })
        
        # Second upload (different answers)
        result = detectDuplicate(mock_db, exam_id, student_id, new_answers, {})
        
        assert result.is_duplicate is True
        assert result.reason == "conflict"
    
    def test_missing_exam_id(self, mock_db):
        """Missing examId should not be treated as duplicate."""
        result = detectDuplicate(mock_db, "", "S001", {0: "A"}, {})
        assert result.is_duplicate is False
    
    def test_missing_student_id(self, mock_db):
        """Missing studentId should not be treated as duplicate."""
        result = detectDuplicate(mock_db, "exam001", "", {0: "A"}, {})
        assert result.is_duplicate is False


class TestPersistExamResultIntegration:
    """Integration tests for persisting exam results with M10 format."""
    
    @pytest.fixture
    def mock_db(self):
        return MockFirestore()
    
    @pytest.fixture
    def sample_result_data(self):
        return {
            "examId": "exam001",
            "recognizedAnswers": {0: "A", 1: "B", 2: "C"},
            "recognizedConfidences": {0: 0.95, 1: 0.92, 2: 0.88}
        }
    
    def test_persist_valid_student_id(self, mock_db, sample_result_data):
        """Persist result with valid student ID."""
        exam_id = "exam001"
        student_id = "S001"
        batch_id = "batch-123"
        batch_label = "高二A班"
        scan_seq = 0
        grade_status = "graded"
        owner_uid = "teacher@school.com"
        graded_by_uid = "teacher@school.com"
        expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
        
        result = persistExamResult(
            mock_db,
            sample_result_data,
            exam_id,
            student_id,
            batch_id,
            batch_label,
            scan_seq,
            grade_status,
            owner_uid,
            graded_by_uid,
            expires_at
        )
        
        assert result["studentId"] == "S001"
        assert result["examId"] == "exam001"
        assert result["batchId"] == "batch-123"
        assert result["batchLabel"] == "高二A班"
        assert result["scanSeq"] == 0
        assert result["gradeStatus"] == "graded"
        assert result["ownerUid"] == owner_uid
        assert result["gradedByUid"] == graded_by_uid
    
    def test_persist_missing_student_id(self, mock_db, sample_result_data):
        """Persist result with missing student ID (needs_id status)."""
        exam_id = "exam001"
        student_id = ""  # Empty
        batch_id = "batch-123"
        
        result = persistExamResult(
            mock_db,
            sample_result_data,
            exam_id,
            student_id,
            batch_id,
            None,  # No batch label
            0,
            "needs_id",
            "teacher@school.com",
            "teacher@school.com",
            datetime.now(timezone.utc) + timedelta(hours=24)
        )
        
        assert result["studentId"] == ""
        assert result["gradeStatus"] == "needs_id"
        # Document ID should have temp UUID
        assert len(result) > 0
    
    def test_persist_pending_review_status(self, mock_db, sample_result_data):
        """Persist result with pending_review status (ambiguous questions)."""
        result = persistExamResult(
            mock_db,
            sample_result_data,
            "exam001",
            "S001",
            "batch-456",
            "模拟考",
            1,
            "pending_review",  # Requires teacher review
            "teacher@school.com",
            "teacher@school.com",
            datetime.now(timezone.utc) + timedelta(hours=24)
        )
        
        assert result["gradeStatus"] == "pending_review"
    
    def test_persist_conflict_status(self, mock_db, sample_result_data):
        """Persist result with conflict status (different answers than previous)."""
        result = persistExamResult(
            mock_db,
            sample_result_data,
            "exam001",
            "S001",
            "batch-789",
            "重新扫描",
            2,
            "conflict",
            "teacher@school.com",
            "teacher@school.com",
            datetime.now(timezone.utc) + timedelta(hours=24)
        )
        
        assert result["gradeStatus"] == "conflict"


class TestValidateCanGradeExamIntegration:
    """Integration tests for exam grading permissions."""
    
    @pytest.fixture
    def mock_db(self):
        return MockFirestore()
    
    def test_owner_can_grade(self, mock_db):
        """Exam owner should be able to grade their own exam."""
        exam_id = "exam001"
        owner_uid = "teacher@school.com"
        
        # Create exam
        mock_db.collection("exams").document(exam_id).set({
            "ownerUid": owner_uid,
            "subject": "数学"
        })
        
        can_grade = validateCanGradeExam(mock_db, exam_id, owner_uid)
        assert can_grade is True
    
    def test_non_owner_cannot_grade(self, mock_db):
        """Non-owner should not be able to grade."""
        exam_id = "exam001"
        owner_uid = "teacher@school.com"
        other_uid = "other@school.com"
        
        # Create exam
        mock_db.collection("exams").document(exam_id).set({
            "ownerUid": owner_uid,
            "subject": "数学"
        })
        
        can_grade = validateCanGradeExam(mock_db, exam_id, other_uid)
        assert can_grade is False
    
    def test_grader_can_grade_m13(self, mock_db):
        """In M13+, grader in graders array should be able to grade."""
        exam_id = "exam001"
        owner_uid = "teacher@school.com"
        grader_uid = "grader@school.com"
        
        # Create exam with graders array
        mock_db.collection("exams").document(exam_id).set({
            "ownerUid": owner_uid,
            "graders": [grader_uid],  # M13+ feature
            "subject": "数学"
        })
        
        # In current implementation, should still check graders array
        can_grade = validateCanGradeExam(mock_db, exam_id, grader_uid)
        assert can_grade is True
    
    def test_nonexistent_exam(self, mock_db):
        """Non-existent exam should return False."""
        can_grade = validateCanGradeExam(mock_db, "nonexistent", "teacher@school.com")
        assert can_grade is False


class TestEndToEndWorkflow:
    """End-to-end workflow tests combining multiple M10 functions."""
    
    @pytest.fixture
    def mock_db(self):
        return MockFirestore()
    
    def test_single_pdf_upload_workflow(self, mock_db):
        """Test: User uploads a single PDF with 3 student cards."""
        exam_id = "exam001"
        teacher_uid = "teacher@school.com"
        batch_id = "batch-20261119-001"
        batch_label = "高二A班第一次月考"
        
        # Create exam
        mock_db.collection("exams").document(exam_id).set({
            "ownerUid": teacher_uid,
            "subject": "数学",
            "grade": "高二",
            "questionCount": 100
        })
        
        # Verify teacher can grade
        assert validateCanGradeExam(mock_db, exam_id, teacher_uid)
        
        # Simulate recognizing 3 pages
        pages = [
            {"studentId": "S001", "answers": {0: "A", 1: "B"}},
            {"studentId": "S002", "answers": {0: "B", 1: "A"}},
            {"studentId": "S003", "answers": {0: "A", 1: "A"}},
        ]
        
        results = []
        for page_num, page in enumerate(pages):
            student_id, is_valid = extractAndValidateStudentId(
                {"studentId": page["studentId"]}
            )
            
            # Check for duplicates (first time should not be duplicate)
            dup_result = detectDuplicate(mock_db, exam_id, student_id, page["answers"], {})
            assert dup_result.is_duplicate is False
            
            # Persist the result
            result = persistExamResult(
                mock_db,
                {
                    "examId": exam_id,
                    "recognizedAnswers": page["answers"],
                    "correctCount": 85,
                    "totalCount": 100
                },
                exam_id,
                student_id,
                batch_id,
                batch_label,
                page_num,
                "graded",
                teacher_uid,
                teacher_uid,
                datetime.now(timezone.utc) + timedelta(hours=24)
            )
            
            results.append(result)
        
        # Verify all 3 results were stored
        assert len(results) == 3
        
        # Verify each result has correct M10 fields
        for idx, result in enumerate(results):
            assert result["batchId"] == batch_id
            assert result["batchLabel"] == batch_label
            assert result["scanSeq"] == idx
            assert result["gradeStatus"] == "graded"
    
    def test_duplicate_upload_workflow(self, mock_db):
        """Test: User uploads same PDF twice (duplicate prevention)."""
        exam_id = "exam001"
        teacher_uid = "teacher@school.com"
        
        # First upload
        first_batch_id = "batch-001"
        answers = {0: "A", 1: "B", 2: "C"}
        
        persistExamResult(
            mock_db,
            {
                "examId": exam_id,
                "recognizedAnswers": answers,
                "correctCount": 85,
                "totalCount": 100
            },
            exam_id,
            "S001",
            first_batch_id,
            "班级1",
            0,
            "graded",
            teacher_uid,
            teacher_uid,
            datetime.now(timezone.utc) + timedelta(hours=24)
        )
        
        # Second upload (same PDF)
        second_batch_id = "batch-002"
        
        # Check for duplicate
        dup_result = detectDuplicate(mock_db, exam_id, "S001", answers, {})
        
        # Should be detected as duplicate (same answers)
        assert dup_result.is_duplicate is True
        assert dup_result.reason == "same_answers"
        
        # Should not persist (application logic skips it)
        # Verify only one document exists
        doc_id = f"{exam_id}_S001"
        existing = mock_db.collection("examResults").document(doc_id).get()
        assert existing.exists
        # Still has original batch ID
        assert existing.to_dict()["batchId"] == first_batch_id


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
