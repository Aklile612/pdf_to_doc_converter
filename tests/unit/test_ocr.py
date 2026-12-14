"""OCR extraction: recognized words become positioned spans, low-confidence
words are dropped, and a missing Tesseract is reported, not crashed on.
Recognition is mocked here; a real end-to-end run lives in
tests/integration/test_ocr.py."""

from __future__ import annotations

import sys

import pymupdf
import pytest

from pdf2doc.errors import ConversionError
from pdf2doc.layout.config import DEFAULT_CONFIG
from pdf2doc.layout.extract.ocr import (
    OcrMode,
    ensure_available,
    ocr_page,
    should_ocr,
)
from pdf2doc.layout.model import Picture


def _blank_page() -> pymupdf.Page:
    return pymupdf.open().new_page(width=612, height=792)


def _words(**columns) -> dict:
    return columns


def test_ocr_page_turns_words_into_positioned_spans(monkeypatch):
    pytesseract = pytest.importorskip("pytesseract")
    data = _words(
        text=["", "Invoice", "12345"],
        conf=[-1, 96, 91],
        left=[0, 300, 600],
        top=[0, 600, 600],
        width=[0, 150, 120],
        height=[0, 30, 30],
    )
    monkeypatch.setattr(pytesseract, "image_to_data", lambda *a, **k: data)

    spans = ocr_page(_blank_page(), DEFAULT_CONFIG)

    assert [s.text for s in spans] == ["Invoice", "12345"]
    scale = 72.0 / DEFAULT_CONFIG.ocr_dpi
    first = spans[0]
    assert first.x0 == pytest.approx(300 * scale)
    assert first.x1 == pytest.approx(450 * scale)
    assert first.size == pytest.approx(30 * scale)
    assert first.color == "000000"


def test_ocr_page_drops_low_confidence_words(monkeypatch):
    pytesseract = pytest.importorskip("pytesseract")
    data = _words(
        text=["solid", "noise"],
        conf=[95, 10],
        left=[10, 10],
        top=[10, 50],
        width=[40, 40],
        height=[20, 20],
    )
    monkeypatch.setattr(pytesseract, "image_to_data", lambda *a, **k: data)

    spans = ocr_page(_blank_page(), DEFAULT_CONFIG)

    assert [s.text for s in spans] == ["solid"]


def test_ensure_available_without_pytesseract_explains_install(monkeypatch):
    monkeypatch.setitem(sys.modules, "pytesseract", None)

    with pytest.raises(ConversionError, match=r"pip install 'pdf2doc-layout\[ocr\]'"):
        ensure_available()


def test_ensure_available_without_tesseract_binary_explains_install(monkeypatch):
    pytesseract = pytest.importorskip("pytesseract")

    def missing():
        raise pytesseract.TesseractNotFoundError()

    monkeypatch.setattr(pytesseract, "get_tesseract_version", missing)

    with pytest.raises(ConversionError, match="Tesseract"):
        ensure_available()


def _picture(x0, y0, x1, y1) -> Picture:
    return Picture(x0=x0, y0=y0, x1=x1, y1=y1, data=b"")


PAGE = pymupdf.Rect(0, 0, 612, 792)


def test_auto_ocrs_a_page_sized_image_with_no_text():
    full_page = [_picture(0, 0, 612, 792)]
    assert should_ocr(OcrMode.AUTO, 0, full_page, PAGE, DEFAULT_CONFIG)


def test_auto_skips_a_page_that_already_has_text():
    full_page = [_picture(0, 0, 612, 792)]
    assert not should_ocr(OcrMode.AUTO, 500, full_page, PAGE, DEFAULT_CONFIG)


def test_auto_skips_a_small_figure():
    small = [_picture(0, 0, 100, 100)]
    assert not should_ocr(OcrMode.AUTO, 0, small, PAGE, DEFAULT_CONFIG)


def test_force_ocrs_even_a_plain_text_page():
    assert should_ocr(OcrMode.FORCE, 5000, [], PAGE, DEFAULT_CONFIG)


def test_off_never_ocrs():
    full_page = [_picture(0, 0, 612, 792)]
    assert not should_ocr(OcrMode.OFF, 0, full_page, PAGE, DEFAULT_CONFIG)
