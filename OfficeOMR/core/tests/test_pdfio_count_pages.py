"""Unit tests for pdfio.count_pages (used to enforce upload page limits).

count_pages must be cheap (no page rendering) and must handle both multi-page
PDFs and single images, so the Cloud Function can reject oversized uploads
before running the expensive recognition pipeline.
"""

import io

import pytest
import numpy as np
import cv2

from omr_core import pdfio


def _make_pdf(page_count: int) -> bytes:
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    for _ in range(page_count):
        pdf.drawString(100, 750, "OfficeOMR")
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _make_png() -> bytes:
    img = np.full((200, 150), 255, dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", img)
    assert ok
    return encoded.tobytes()


def test_count_pages_pdf_multipage():
    data = _make_pdf(3)
    assert pdfio.count_pages(data, filename="scan.pdf") == 3


def test_count_pages_pdf_without_extension_hint():
    # The Cloud Function only passes a generic filename, so the magic bytes
    # (``%PDF``) must be enough to detect the format.
    data = _make_pdf(2)
    assert pdfio.count_pages(data, filename="upload") == 2


def test_count_pages_single_image():
    assert pdfio.count_pages(_make_png(), filename="upload") == 1


def test_count_pages_invalid_payload_raises():
    with pytest.raises(ValueError):
        pdfio.count_pages(b"not an image and not a pdf", filename="upload")
