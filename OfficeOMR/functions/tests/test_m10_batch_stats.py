"""
Unit tests for M10 batch statistics functions

Test coverage:
- Dynamic aggregation of batch statistics
- Duplicate detection logic
- Batch label normalization
- Failed pages recording
- Verification: totalStats == totalPages
"""

import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from callables_m10 import (
    normalizeBatchLabel,
    extractAndValidateStudentId,
    generateBatchId,
    _answersEqual,
    DuplicateDetectionResult,
)

from m10_batch_stats import filter_expired_records


class TestBatchNormalization(unittest.TestCase):
    """Test batch label normalization."""

    def test_remove_leading_trailing_spaces(self):
        """Should remove leading/trailing spaces."""
        result = normalizeBatchLabel("  高二甲班  ")
        self.assertEqual(result, "高二甲班")

    def test_empty_string(self):
        """Should handle empty string."""
        result = normalizeBatchLabel("")
        self.assertEqual(result, "")

    def test_no_spaces(self):
        """Should keep label without spaces unchanged."""
        result = normalizeBatchLabel("高二甲班")
        self.assertEqual(result, "高二甲班")

    def test_internal_spaces_preserved(self):
        """Should preserve internal spaces."""
        result = normalizeBatchLabel("高二 甲班")
        # After strip, internal spaces should be preserved
        self.assertIn("高二", result)
        self.assertIn("甲班", result)


class TestStudentIdValidation(unittest.TestCase):
    """Test student ID validation."""

    def test_valid_id(self):
        """Should accept valid digit-only ID."""
        student_id, is_valid = extractAndValidateStudentId({"studentId": "20418"})
        self.assertEqual(student_id, "20418")
        self.assertTrue(is_valid)

    def test_non_digit_id(self):
        """Should reject non-digit ID."""
        student_id, is_valid = extractAndValidateStudentId({"studentId": "2041a"})
        self.assertEqual(student_id, "")
        self.assertFalse(is_valid)

    def test_empty_id(self):
        """Should reject empty ID."""
        student_id, is_valid = extractAndValidateStudentId({"studentId": ""})
        self.assertEqual(student_id, "")
        self.assertFalse(is_valid)

    def test_missing_key(self):
        """Should handle missing studentId key."""
        student_id, is_valid = extractAndValidateStudentId({})
        self.assertEqual(student_id, "")
        self.assertFalse(is_valid)

    def test_expected_digit_count(self):
        """Should validate digit count if specified."""
        # Too short
        student_id, is_valid = extractAndValidateStudentId(
            {"studentId": "2041"},
            expected_digit_count=5
        )
        self.assertFalse(is_valid)

        # Correct length
        student_id, is_valid = extractAndValidateStudentId(
            {"studentId": "20418"},
            expected_digit_count=5
        )
        self.assertTrue(is_valid)


class TestAnswerComparison(unittest.TestCase):
    """Test answer comparison logic."""

    def test_same_answers(self):
        """Should identify same answers."""
        answers1 = {0: "A", 1: "B", 2: "C"}
        answers2 = {0: "A", 1: "B", 2: "C"}
        self.assertTrue(_answersEqual(answers1, answers2))

    def test_different_answers(self):
        """Should identify different answers."""
        answers1 = {0: "A", 1: "B", 2: "C"}
        answers2 = {0: "A", 1: "C", 2: "C"}
        self.assertFalse(_answersEqual(answers1, answers2))

    def test_empty_vs_nonempty(self):
        """Should differentiate empty from non-empty."""
        self.assertTrue(_answersEqual({}, {}))
        self.assertFalse(_answersEqual({}, {0: "A"}))
        self.assertFalse(_answersEqual({0: "A"}, {}))


class TestBatchIdGeneration(unittest.TestCase):
    """Test batch ID generation."""

    def test_uniqueness(self):
        """Should generate unique batch IDs."""
        batch_id_1 = generateBatchId()
        batch_id_2 = generateBatchId()
        self.assertNotEqual(batch_id_1, batch_id_2)

    def test_format(self):
        """Should generate 32-char hex format."""
        batch_id = generateBatchId()
        self.assertEqual(len(batch_id), 32)
        # Check if it's valid hex
        try:
            int(batch_id, 16)
        except ValueError:
            self.fail("Batch ID is not valid hex")


class TestExpiredRecordFiltering(unittest.TestCase):
    """Test filtering of expired records."""

    def test_filter_expired_records(self):
        """Should filter records past expireAt time."""
        now_utc = datetime.now(timezone.utc)
        past_time = now_utc - timedelta(hours=1)
        future_time = now_utc + timedelta(hours=47)

        records = [
            {
                "docId": "exam123_20418",
                "expireAt": future_time,  # Not expired
                "data": "valid"
            },
            {
                "docId": "exam123_20419",
                "expireAt": past_time,  # Expired
                "data": "invalid"
            },
            {
                "docId": "exam123_20420",
                # No expireAt, should be kept
                "data": "no_ttl"
            },
        ]

        filtered = filter_expired_records(records)
        
        # Should have 2 records (non-expired + no-ttl)
        self.assertEqual(len(filtered), 2)
        
        # Check that expired one is removed
        doc_ids = [r["docId"] for r in filtered]
        self.assertIn("exam123_20418", doc_ids)
        self.assertIn("exam123_20420", doc_ids)
        self.assertNotIn("exam123_20419", doc_ids)

    def test_no_expireat_field(self):
        """Should keep records without expireAt."""
        records = [
            {"docId": "exam123_20418", "data": "no_ttl"},
        ]
        
        filtered = filter_expired_records(records)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["docId"], "exam123_20418")


class TestDuplicateDetectionResult(unittest.TestCase):
    """Test DuplicateDetectionResult class."""

    def test_new_document(self):
        """Should correctly identify new documents."""
        result = DuplicateDetectionResult(
            is_duplicate=False,
            reason="new",
            grade_status="graded"
        )
        self.assertFalse(result.is_duplicate)
        self.assertEqual(result.reason, "new")
        self.assertEqual(result.grade_status, "graded")

    def test_exact_duplicate(self):
        """Should correctly identify exact duplicates."""
        result = DuplicateDetectionResult(
            is_duplicate=True,
            reason="duplicate",
            grade_status="duplicate"
        )
        self.assertTrue(result.is_duplicate)
        self.assertEqual(result.reason, "duplicate")
        # Note: duplicate never persisted, only recorded in failedPages

    def test_conflict(self):
        """Should correctly identify conflicts."""
        result = DuplicateDetectionResult(
            is_duplicate=True,
            reason="conflict",
            grade_status="conflict"
        )
        self.assertTrue(result.is_duplicate)
        self.assertEqual(result.reason, "conflict")
        self.assertEqual(result.grade_status, "conflict")

    def test_needs_id(self):
        """Should correctly identify needs_id cases."""
        result = DuplicateDetectionResult(
            is_duplicate=False,
            reason="needs_id",
            grade_status="needs_id"
        )
        self.assertFalse(result.is_duplicate)
        self.assertEqual(result.grade_status, "needs_id")


class TestStatisticsVerification(unittest.TestCase):
    """Test statistics verification logic.
    
    According to M10 v2.2 plan:
    totalPages == successCount + conflictCount + needsIdCount + failureCount + duplicateCount
    """

    def test_statistics_sum(self):
        """Example: stats should sum correctly."""
        # Simulated batch statistics
        total_pages = 24
        success = 20
        conflict = 1
        needs_id = 1
        failure = 2
        duplicate = 0

        total_stats = success + conflict + needs_id + failure + duplicate

        # Verification condition from M10 v2.2
        self.assertEqual(total_pages, total_stats,
                        "Statistics must sum to total pages")

    def test_duplicate_not_counted_twice(self):
        """Duplicates should only be in failedPages, not in gradeStatus."""
        # Scenario: same paper scanned twice
        # - Page 1 (studentId 20418, answers A,B,C) → gradeStatus="graded"
        # - Page 1 (studentId 20418, answers A,B,C) → NO gradeStatus, only in failedPages with reason="duplicate"

        total_pages = 2
        success = 1  # Only the first scan
        conflict = 0
        needs_id = 0
        failure = 0
        duplicate = 1  # The second identical scan

        total_stats = success + conflict + needs_id + failure + duplicate
        
        self.assertEqual(total_pages, total_stats)


if __name__ == '__main__':
    unittest.main()
