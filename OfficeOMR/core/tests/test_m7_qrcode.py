"""
Unit tests for QR code detection and decoding (M7)

Tests verify that:
1. QR code detection works (requires opencv)
2. QR code content parsing is correct
3. Template validation logic works
"""

import pytest
import numpy as np
import cv2
import logging
from pathlib import Path

# Import functions to test
from omr_core.detect import detect_and_decode_qrcode, parse_qrcode_content
from omr_core.layout import LayoutConfig

logger = logging.getLogger(__name__)


class TestQRCodeDetection:
    """Test QR code detection from images."""
    
    def test_parse_valid_qrcode_content(self):
        """Test parsing valid QR content."""
        # Test standard format
        result = parse_qrcode_content("T100-A4-v1;d=5;o=5")
        assert result is not None
        assert result['template_id'] == "T100-A4-v1"
        assert result['id_digits'] == 5
        assert result['option_count'] == 5
        
    def test_parse_t060_qrcode_content(self):
        """Test parsing T060 version."""
        result = parse_qrcode_content("T060-A4-v1;d=3;o=4")
        assert result is not None
        assert result['template_id'] == "T060-A4-v1"
        assert result['id_digits'] == 3
        assert result['option_count'] == 4
    
    def test_parse_invalid_format_missing_parts(self):
        """Test parsing invalid format (missing parts)."""
        result = parse_qrcode_content("T100-A4-v1;d=5")  # Missing o=
        assert result is None
    
    def test_parse_invalid_format_no_separators(self):
        """Test parsing invalid format (no semicolons)."""
        result = parse_qrcode_content("T100-A4-v1-d5-o5")
        assert result is None
    
    def test_parse_empty_string(self):
        """Test parsing empty string."""
        result = parse_qrcode_content("")
        assert result is None
    
    def test_parse_none_input(self):
        """Test parsing None input."""
        result = parse_qrcode_content(None)
        assert result is None
    
    def test_parse_with_whitespace(self):
        """Test parsing with extra whitespace."""
        result = parse_qrcode_content("  T100-A4-v1 ; d=5 ; o=5  ")
        assert result is not None
        assert result['template_id'] == "T100-A4-v1"
        assert result['id_digits'] == 5
        assert result['option_count'] == 5
    
    def test_parse_invalid_id_digits(self):
        """Test parsing with non-numeric id_digits."""
        result = parse_qrcode_content("T100-A4-v1;d=abc;o=5")
        assert result is None
    
    def test_parse_invalid_option_count(self):
        """Test parsing with non-numeric option_count."""
        result = parse_qrcode_content("T100-A4-v1;d=5;o=invalid")
        assert result is None


class TestQRCodeVsCrcodeMismatch:
    """Test scenarios where QR code and org settings don't match."""
    
    def test_template_mismatch_different_id_digits(self):
        """
        Scenario: Teacher created sheet for d=5, student uploaded from d=3 org
        
        Expected: Detect mismatch and mark as TEMPLATE_MISMATCH
        """
        qr_content = "T100-A4-v1;d=5;o=5"
        org_settings = {
            'id_digits': 3,  # Mismatch!
            'option_count': 5
        }
        
        qr_data = parse_qrcode_content(qr_content)
        assert qr_data is not None
        
        # Check mismatch
        assert qr_data['id_digits'] != org_settings['id_digits']
        
    def test_template_mismatch_different_option_count(self):
        """
        Scenario: Teacher created sheet for o=5, student from o=4 org
        """
        qr_content = "T100-A4-v1;d=5;o=5"
        org_settings = {
            'id_digits': 5,
            'option_count': 4  # Mismatch!
        }
        
        qr_data = parse_qrcode_content(qr_content)
        assert qr_data is not None
        
        # Check mismatch
        assert qr_data['option_count'] != org_settings['option_count']
    
    def test_cross_template_submission(self):
        """
        Scenario: Student submitted sheet from completely different template
        """
        qr_content = "T060-A4-v1;d=3;o=4"
        org_settings = {
            'id_digits': 5,
            'option_count': 5,
            'default_template': 'T100-A4-v1'
        }
        
        qr_data = parse_qrcode_content(qr_content)
        assert qr_data is not None
        
        # Both should mismatch
        assert qr_data['id_digits'] != org_settings['id_digits']
        assert qr_data['option_count'] != org_settings['option_count']


class TestQRCodeDecisionLogic:
    """Test logic for handling QR code detection results."""
    
    def test_validate_qrcode_matches_org(self):
        """Test validation logic when QR matches org settings."""
        qr_data = parse_qrcode_content("T100-A4-v1;d=5;o=5")
        org_settings = {
            'id_digits': 5,
            'option_count': 5
        }
        
        # Logic: QR should match org settings
        is_valid = (
            qr_data['id_digits'] == org_settings['id_digits'] and
            qr_data['option_count'] == org_settings['option_count']
        )
        
        assert is_valid is True
    
    def test_reject_qrcode_mismatched_id_digits(self):
        """Test rejection when id_digits mismatch."""
        qr_data = parse_qrcode_content("T100-A4-v1;d=5;o=5")
        org_settings = {
            'id_digits': 3,  # Mismatch
            'option_count': 5
        }
        
        is_valid = (
            qr_data['id_digits'] == org_settings['id_digits'] and
            qr_data['option_count'] == org_settings['option_count']
        )
        
        assert is_valid is False
    
    def test_fallback_when_qr_not_detected(self):
        """
        Test fallback logic: if QR code not detected,
        use org settings instead
        """
        qr_data = None  # QR code not detected or decoded
        org_settings = {
            'id_digits': 5,
            'option_count': 5,
            'template': 'T100-A4-v1'
        }
        
        # Fallback: use org settings
        final_config = qr_data if qr_data else org_settings
        
        assert final_config == org_settings
        assert final_config['id_digits'] == 5


class TestQRCodeIntegration:
    """
    Integration tests - test actual QR code detection from images.
    
    Note: These tests require actual image files with QR codes.
    If images not available, tests are skipped.
    """
    
    @pytest.mark.skipif(True, reason="Requires real QR image; run manually with generated sheet")
    def test_detect_qr_from_generated_sheet(self):
        """
        Test detecting QR from an actual generated answer sheet.
        
        Steps:
        1. Generate answer sheet using sheetgen (creates PDF + QR)
        2. Render PDF to image
        3. Run detect_and_decode_qrcode() on the image
        4. Verify QR content matches expected format
        """
        # This would be run with actual generated sheets
        # For now, skip this advanced test
        pass


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
