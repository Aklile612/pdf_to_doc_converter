"""Optical character recognition for scanned and image-only pages.

Tesseract reads a rasterized page and returns each recognized word with a box;
those boxes become Spans positioned in PDF points, so the rest of the pipeline
rebuilds rows, paragraphs, and alignment from them and the scan's layout is
kept. pytesseract, Pillow, and the Tesseract engine are optional, so they are
imported lazily and a missing piece raises a ConversionError that says how to
install it.
"""

from __future__ import annotations

from enum import Enum

import pymupdf

from pdf2doc.errors import ConversionError
from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.fonts import clean_text, resolve_font
from pdf2doc.layout.model import DESCENT, Span

INSTALL_HINT = (
    "OCR needs the Tesseract engine and its Python bindings. Install the Python "
    "extra with `pip install 'pdf2doc-layout[ocr]'`, then install Tesseract: "
    "`apt install tesseract-ocr` (Debian/Ubuntu), `brew install tesseract` (macOS), "
    "or `choco install tesseract` (Windows)."
)

_OCR_FONT = resolve_font("Helvetica", 0)


class OcrMode(str, Enum):
    """When to read text from the page image instead of the PDF's text layer."""

    OFF = "off"
    """Never run OCR."""
    AUTO = "auto"
    """Run OCR only on pages that look scanned (little text, a page-sized image)."""
    FORCE = "force"
    """Run OCR on every converted page."""


def ensure_available() -> None:
    """Raise ConversionError with install steps unless OCR can run."""
    try:
        import pytesseract
    except ImportError:
        raise ConversionError(INSTALL_HINT) from None
    try:
        pytesseract.get_tesseract_version()
    except Exception:
        raise ConversionError(INSTALL_HINT) from None


def should_ocr(
    mode: OcrMode,
    text_chars: int,
    pictures: list,
    page: pymupdf.Rect,
    config: LayoutConfig,
) -> bool:
    """Decide whether to OCR this page under the given mode.

    In AUTO, a page is treated as scanned when it has almost no extractable
    text yet a single image covers most of it. Finer detection is issue #9.
    """
    if mode is OcrMode.OFF:
        return False
    if mode is OcrMode.FORCE:
        return True
    if text_chars > config.ocr_text_char_threshold:
        return False
    page_area = page.width * page.height
    if page_area <= 0:
        return False
    return any(_coverage(p, page_area) >= config.ocr_image_coverage for p in pictures)


def drop_background(pictures: list, page: pymupdf.Rect, config: LayoutConfig) -> list:
    """Remove page-sized images (the scan itself), keeping smaller figures."""
    page_area = page.width * page.height
    if page_area <= 0:
        return pictures
    return [p for p in pictures if _coverage(p, page_area) < config.ocr_image_coverage]


def ocr_page(page: pymupdf.Page, config: LayoutConfig) -> list[Span]:
    """Recognize the page's text and return it as positioned Spans.

    Coordinates come back in image pixels at config.ocr_dpi and are scaled to
    PDF points so they line up with anything extracted normally.
    """
    import pytesseract
    from PIL import Image

    pixmap = page.get_pixmap(dpi=config.ocr_dpi, colorspace=pymupdf.csGRAY)
    image = Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples)
    try:
        data = pytesseract.image_to_data(
            image, lang=config.ocr_language, output_type=pytesseract.Output.DICT
        )
    except pytesseract.TesseractError as exc:
        raise ConversionError(f"Tesseract could not read the page: {exc}") from exc

    scale = 72.0 / config.ocr_dpi
    spans: list[Span] = []
    for text, conf, left, top, width, height in zip(
        data["text"],
        data["conf"],
        data["left"],
        data["top"],
        data["width"],
        data["height"],
        strict=True,
    ):
        text = clean_text(text).strip()
        if not text or float(conf) < config.ocr_min_confidence:
            continue
        size = height * scale
        y1 = (top + height) * scale
        spans.append(
            Span(
                text=text,
                x0=left * scale,
                y0=top * scale,
                x1=(left + width) * scale,
                y1=y1,
                baseline=y1 - DESCENT * size,
                size=size,
                font=_OCR_FONT,
                color="000000",
            )
        )
    return spans


def _coverage(picture, page_area: float) -> float:
    area = (picture.x1 - picture.x0) * (picture.y1 - picture.y0)
    return area / page_area if page_area > 0 else 0.0
