"""
M9 步骤 A - 题数传递验证（简化版）

验证：
1. `recognize_sheet_image()` callable 接受 `question_count` 并传给 `recognize()`
2. `downloadExamSheetPdf()` callable 读取 Firestore 的 questionCount 并传给 generate_pdf()
3. PDF 生成时根据 question_count 限制题目数量
"""

import pytest


def test_recognize_sheet_image_accepts_question_count():
    """Test that recognize_sheet_image() signature accepts question_count."""
    import sys
    from pathlib import Path
    
    repo_root = Path(__file__).parent.parent.parent
    sys.path.insert(0, str(repo_root / "functions"))
    
    from callables_m7 import recognize_sheet_image
    import inspect
    
    sig = inspect.signature(recognize_sheet_image)
    
    # Check that question_count parameter exists
    assert 'question_count' in sig.parameters, \
        f"recognize_sheet_image missing question_count parameter. Got: {list(sig.parameters.keys())}"
    
    print(f"✅ recognize_sheet_image has question_count parameter")


def test_pipeline_recognize_accepts_question_count():
    """Test that pipeline.recognize() signature accepts question_count."""
    import sys
    from pathlib import Path
    
    repo_root = Path(__file__).parent.parent
    sys.path.insert(0, str(repo_root))
    
    from omr_core import pipeline
    import inspect
    
    sig = inspect.signature(pipeline.recognize)
    
    # Check that question_count parameter exists
    assert 'question_count' in sig.parameters, \
        f"pipeline.recognize missing question_count parameter. Got: {list(sig.parameters.keys())}"
    
    print(f"✅ pipeline.recognize has question_count parameter")


def test_generate_pdf_accepts_question_count():
    """Test that generate_pdf() signature accepts question_count."""
    import sys
    from pathlib import Path
    
    repo_root = Path(__file__).parent.parent.parent
    sys.path.insert(0, str(repo_root / "functions"))
    
    from sheetgen.builder import generate_pdf
    import inspect
    
    sig = inspect.signature(generate_pdf)
    
    # Check that question_count parameter exists
    assert 'question_count' in sig.parameters, \
        f"generate_pdf missing question_count parameter. Got: {list(sig.parameters.keys())}"
    
    print(f"✅ generate_pdf has question_count parameter")


def test_pdf_generation_respects_question_count():
    """Test that generate_pdf() with question_count produces different PDFs."""
    import sys
    from pathlib import Path
    
    repo_root = Path(__file__).parent.parent.parent
    sys.path.insert(0, str(repo_root / "functions"))
    
    from sheetgen.builder import generate_pdf
    from sheetgen.layout import TemplatePresets
    
    layout = TemplatePresets.T100_A4_v1()
    
    # Generate PDFs with different question counts
    pdf_30 = generate_pdf(
        layout=layout,
        school_name="Test",
        exam_name="Exam",
        subject_name="Math",
        qr_data="test_qr",
        question_count=30
    )
    
    pdf_100 = generate_pdf(
        layout=layout,
        school_name="Test",
        exam_name="Exam",
        subject_name="Math",
        qr_data="test_qr",
        question_count=100
    )
    
    # PDFs should be different sizes (30 questions < 100 questions)
    assert len(pdf_30) < len(pdf_100), \
        f"PDF with 30 questions ({len(pdf_30)} bytes) should be smaller than 100 questions ({len(pdf_100)} bytes)"
    
    print(f"✅ PDF(30 q)={len(pdf_30)} bytes < PDF(100 q)={len(pdf_100)} bytes")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
