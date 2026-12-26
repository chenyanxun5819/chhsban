"""
Unit tests for M10 duplicate prevention and data model updates.
Tests: studentId validation, duplicate detection, QR parsing, gradeStatus logic
"""

import pytest
from datetime import datetime, timezone, timedelta
import uuid

# Note: Import functions from callables_m10
# In a real environment, you would import:
# from functions.callables_m10 import (
#     extractAndValidateStudentId,
#     detectDuplicate,
#     DuplicateDetectionResult,
#     validateCanGradeExam,
#     parseQRPayload,
#     generateBatchId,
#     GradeStatus
# )

# For now, define test cases inline or mock the dependencies


class TestStudentIdValidation:
    """Test extractAndValidateStudentId function."""

    def test_valid_student_id(self):
        """Valid numeric student ID should pass."""
        from functions.callables_m10 import extractAndValidateStudentId
        
        recognized = {"studentId": "12345"}
        student_id, is_valid = extractAndValidateStudentId(recognized)
        assert student_id == "12345"
        assert is_valid is True

    def test_valid_student_id_with_expected_length(self):
        """Valid numeric student ID with matching length should pass."""
        from functions.callables_m10 import extractAndValidateStudentId
        
        recognized = {"studentId": "1234567890"}
        student_id, is_valid = extractAndValidateStudentId(recognized, expected_digit_count=10)
        assert student_id == "1234567890"
        assert is_valid is True

    def test_missing_student_id(self):
        """Missing studentId should mark as needs_id."""
        from functions.callables_m10 import extractAndValidateStudentId
        
        recognized = {}
        student_id, is_valid = extractAndValidateStudentId(recognized)
        assert student_id == ""
        assert is_valid is False

    def test_empty_student_id(self):
        """Empty studentId should mark as needs_id."""
        from functions.callables_m10 import extractAndValidateStudentId
        
        recognized = {"studentId": ""}
        student_id, is_valid = extractAndValidateStudentId(recognized)
        assert student_id == ""
        assert is_valid is False

    def test_whitespace_student_id(self):
        """Whitespace-only studentId should mark as needs_id."""
        from functions.callables_m10 import extractAndValidateStudentId
        
        recognized = {"studentId": "   "}
        student_id, is_valid = extractAndValidateStudentId(recognized)
        assert student_id == ""
        assert is_valid is False

    def test_non_digit_student_id(self):
        """Non-digit studentId should mark as needs_id."""
        from functions.callables_m10 import extractAndValidateStudentId
        
        recognized = {"studentId": "ABC123"}
        student_id, is_valid = extractAndValidateStudentId(recognized)
        assert student_id == ""
        assert is_valid is False

    def test_wrong_length_student_id(self):
        """StudentId with wrong length should mark as needs_id."""
        from functions.callables_m10 import extractAndValidateStudentId
        
        recognized = {"studentId": "123456"}
        student_id, is_valid = extractAndValidateStudentId(recognized, expected_digit_count=10)
        assert student_id == ""
        assert is_valid is False

    def test_whitespace_trimming(self):
        """Leading/trailing whitespace should be trimmed."""
        from functions.callables_m10 import extractAndValidateStudentId
        
        recognized = {"studentId": "  12345  "}
        student_id, is_valid = extractAndValidateStudentId(recognized)
        assert student_id == "12345"
        assert is_valid is True


class TestQRParsing:
    """Test parseQRPayload function."""

    def test_parse_qr_v1(self):
        """Parse v1 QR code format."""
        from functions.callables_m10 import parseQRPayload
        
        qr_data = "examId=exam123|template=T100"
        parsed = parseQRPayload(qr_data)
        assert parsed["version"] == 1
        assert parsed["examId"] == "exam123"
        assert parsed["template"] == "T100"

    def test_parse_qr_v2(self):
        """Parse v2 QR code format."""
        from functions.callables_m10 import parseQRPayload
        
        qr_data = "v:2|examId=exam456|template=T060"
        parsed = parseQRPayload(qr_data)
        assert parsed["version"] == 2
        assert parsed["examId"] == "exam456"
        assert parsed["template"] == "T060"

    def test_parse_qr_v2_with_extra_fields(self):
        """Parse v2 QR with additional fields."""
        from functions.callables_m10 import parseQRPayload
        
        qr_data = "v:2|examId=exam789|template=T100|org=school123"
        parsed = parseQRPayload(qr_data)
        assert parsed["version"] == 2
        assert parsed["examId"] == "exam789"
        assert parsed["template"] == "T100"
        assert parsed["org"] == "school123"

    def test_parse_qr_missing_exam_id(self):
        """Parse QR without examId should raise error."""
        from functions.callables_m10 import parseQRPayload
        
        qr_data = "template=T100"
        with pytest.raises(ValueError, match="Missing examId"):
            parseQRPayload(qr_data)

    def test_parse_qr_invalid_format(self):
        """Parse invalid QR format should raise error."""
        from functions.callables_m10 import parseQRPayload
        
        qr_data = ""
        with pytest.raises(ValueError):
            parseQRPayload(qr_data)


class TestGradeStatus:
    """Test GradeStatus enum."""

    def test_grade_status_enum_values(self):
        """GradeStatus enum should have all required values."""
        from functions.callables_m10 import GradeStatus
        
        assert GradeStatus.GRADED.value == "graded"
        assert GradeStatus.PENDING_REVIEW.value == "pending_review"
        assert GradeStatus.CONFLICT.value == "conflict"
        assert GradeStatus.NEEDS_ID.value == "needs_id"


class TestBatchIdGeneration:
    """Test generateBatchId function."""

    def test_batch_id_format(self):
        """Generated batch ID should be valid UUID hex."""
        from functions.callables_m10 import generateBatchId
        
        batch_id = generateBatchId()
        assert isinstance(batch_id, str)
        assert len(batch_id) == 32  # UUID hex format
        # Should be valid hex
        int(batch_id, 16)  # This will raise ValueError if not hex

    def test_batch_id_uniqueness(self):
        """Multiple calls should generate different IDs."""
        from functions.callables_m10 import generateBatchId
        
        batch_id_1 = generateBatchId()
        batch_id_2 = generateBatchId()
        assert batch_id_1 != batch_id_2


class TestAnswerComparison:
    """Test answer equality checking."""

    def test_identical_answers(self):
        """Identical answer sets should be equal."""
        from functions.callables_m10 import _answersEqual
        
        answers1 = {0: "A", 1: "B", 2: "C"}
        answers2 = {0: "A", 1: "B", 2: "C"}
        assert _answersEqual(answers1, answers2)

    def test_different_answers(self):
        """Different answer sets should not be equal."""
        from functions.callables_m10 import _answersEqual
        
        answers1 = {0: "A", 1: "B", 2: "C"}
        answers2 = {0: "A", 1: "C", 2: "C"}
        assert not _answersEqual(answers1, answers2)

    def test_empty_answers(self):
        """Both empty answer sets should be equal."""
        from functions.callables_m10 import _answersEqual
        
        assert _answersEqual({}, {})

    def test_one_empty_answers(self):
        """One empty vs one non-empty should not be equal."""
        from functions.callables_m10 import _answersEqual
        
        assert not _answersEqual({}, {0: "A"})
        assert not _answersEqual({0: "A"}, {})

    def test_different_number_of_answers(self):
        """Different number of answers should not be equal."""
        from functions.callables_m10 import _answersEqual
        
        answers1 = {0: "A", 1: "B"}
        answers2 = {0: "A", 1: "B", 2: "C"}
        assert not _answersEqual(answers1, answers2)

    def test_blank_answers(self):
        """Blank (empty string) answers should be compared correctly."""
        from functions.callables_m10 import _answersEqual
        
        # Blank answer represented as empty string
        answers1 = {0: "A", 1: "", 2: "C"}  # Question 1 is blank
        answers2 = {0: "A", 1: "", 2: "C"}
        assert _answersEqual(answers1, answers2)

        # Different blank state
        answers3 = {0: "A", 1: "B", 2: "C"}
        assert not _answersEqual(answers1, answers3)


class TestDuplicateDetectionResult:
    """Test DuplicateDetectionResult class."""

    def test_non_duplicate_result(self):
        """Non-duplicate result should have correct attributes."""
        from functions.callables_m10 import DuplicateDetectionResult
        
        result = DuplicateDetectionResult(is_duplicate=False)
        assert result.is_duplicate is False
        assert result.reason == ""

    def test_duplicate_with_reason(self):
        """Duplicate result should include reason."""
        from functions.callables_m10 import DuplicateDetectionResult
        
        result = DuplicateDetectionResult(
            is_duplicate=True,
            reason="same_answers"
        )
        assert result.is_duplicate is True
        assert result.reason == "same_answers"

    def test_conflict_result(self):
        """Conflict result should be distinguished from same-answer duplicate."""
        from functions.callables_m10 import DuplicateDetectionResult
        
        result = DuplicateDetectionResult(
            is_duplicate=True,
            reason="conflict"
        )
        assert result.is_duplicate is True
        assert result.reason == "conflict"


# ========== Integration-like tests (require Firestore mock) ==========
class TestPersistExamResultIntegration:
    """Test persistExamResult function (requires Firestore mock or integration test)."""

    def test_persist_exam_result_structure(self):
        """Test that persistExamResult creates correct document structure."""
        # This test would require a Firestore emulator or mock
        # For now, just document the expected structure
        pass


class TestValidateCanGradeExamIntegration:
    """Test validateCanGradeExam function (requires Firestore mock)."""

    def test_owner_can_grade(self):
        """Test that exam owner can grade their own exam."""
        # Requires Firestore mock
        pass

    def test_non_owner_cannot_grade(self):
        """Test that non-owner cannot grade."""
        # Requires Firestore mock
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
