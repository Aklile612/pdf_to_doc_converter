"""End-to-end OCR: a scanned, image-only PDF becomes a .docx with real,
selectable text. Recognition is mocked so these run without the Tesseract
engine; test_ocr_reads_a_real_scanned_page runs the actual engine when it is
installed (as CI installs it)."""

from __future__ import annotations

import pymupdf
import pytest
from docx import Document

from pdf2doc import convert
from pdf2doc.errors import ConversionError


def _text(docx) -> str:
    return "\n".join(p.text for p in Document(docx).paragraphs)


def image_only_pdf(path, text_lines: list[str]) -> str:
    """A PDF whose single page is just an image of text, with no text layer."""
    source = pymupdf.open()
    page = source.new_page(width=612, height=792)
    y = 120
    for line in text_lines:
        page.insert_text((96, y), line, fontsize=22)
        y += 44
    raster = page.get_pixmap(dpi=200)

    scanned = pymupdf.open()
    scanned.new_page(width=612, height=792).insert_image(
        pymupdf.Rect(0, 0, 612, 792), pixmap=raster
    )
    scanned.save(path)
    scanned.close()
    source.close()
    return str(path)


@pytest.fixture
def fake_tesseract(monkeypatch):
    """Make OCR available and return whatever recognized words a test sets."""
    pytesseract = pytest.importorskip("pytesseract")
    monkeypatch.setattr(pytesseract, "get_tesseract_version", lambda: "5.0.0")

    def recognize(words):
        data = {"text": [], "conf": [], "left": [], "top": [], "width": [], "height": []}
        for i, word in enumerate(words):
            data["text"].append(word)
            data["conf"].append(95)
            data["left"].append(100 + i * 160)
            data["top"].append(300)
            data["width"].append(140)
            data["height"].append(28)
        monkeypatch.setattr(pytesseract, "image_to_data", lambda *a, **k: data)

    return recognize


def test_auto_ocr_gives_a_scanned_pdf_selectable_text(tmp_path, fake_tesseract):
    fake_tesseract(["Recognized", "scanned", "text"])
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["ignored, recognition is mocked"])
    output = tmp_path / "scan.docx"

    convert(pdf, str(output))

    assert "Recognized scanned text" in _text(str(output))


def test_force_ocr_replaces_a_text_page(tmp_path, fake_tesseract):
    fake_tesseract(["Forced", "words"])
    source = pymupdf.open()
    source.new_page().insert_text((72, 72), "Original digital text")
    pdf = tmp_path / "digital.pdf"
    source.save(pdf)
    source.close()
    output = tmp_path / "digital.docx"

    convert(str(pdf), str(output), ocr="force")

    text = _text(str(output))
    assert "Forced words" in text
    assert "Original digital text" not in text


def test_ocr_off_leaves_a_scanned_page_without_text(tmp_path):
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["Some scanned words"])
    output = tmp_path / "scan.docx"

    convert(pdf, str(output), ocr="off")

    assert _text(str(output)).strip() == ""


def test_invalid_ocr_mode_is_rejected(tmp_path):
    source = pymupdf.open()
    source.new_page().insert_text((72, 72), "hello")
    pdf = tmp_path / "in.pdf"
    source.save(pdf)
    source.close()

    with pytest.raises(ValueError, match="ocr must be one of"):
        convert(str(pdf), str(tmp_path / "out.docx"), ocr="sometimes")


def test_auto_ocr_needs_tesseract_when_a_page_is_scanned(tmp_path, monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "pytesseract", None)
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["words"])

    with pytest.raises(ConversionError, match=r"pip install 'pdf2doc-layout\[ocr\]'"):
        convert(pdf, str(tmp_path / "scan.docx"))


def _tesseract_installed() -> bool:
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
    except Exception:
        return False
    return True


@pytest.mark.skipif(not _tesseract_installed(), reason="Tesseract engine not installed")
def test_ocr_reads_a_real_scanned_page(tmp_path):
    pdf = image_only_pdf(tmp_path / "scan.pdf", ["Invoice Number 12345", "Total Amount Due"])
    output = tmp_path / "scan.docx"

    convert(pdf, str(output))

    text = _text(str(output)).lower()
    assert "invoice" in text
    assert "12345" in text
