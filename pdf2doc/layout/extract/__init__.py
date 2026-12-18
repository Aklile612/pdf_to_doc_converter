"""Step 1: read positioned text, rules, links, images, and tables from a PDF page."""

from __future__ import annotations

import pymupdf

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.extract.drawings import apply_underlines, find_edges, find_rules
from pdf2doc.layout.extract.images import extract_picture
from pdf2doc.layout.extract.metadata import read_info
from pdf2doc.layout.extract.ocr import (
    OcrMode,
    check_language,
    embedded_ocr,
    ensure_available,
    recognize_page,
    should_ocr,
)
from pdf2doc.layout.extract.tables import (
    contains_rule,
    contains_span,
    find_tables,
    place_in_cells,
)
from pdf2doc.layout.extract.text import link_markers, read_text, uri_links
from pdf2doc.layout.model import PageContent, Span, TableBox

__all__ = ["OcrMode", "check_language", "extract_page", "read_info"]


def extract_page(
    page: pymupdf.Page, config: LayoutConfig, ocr: OcrMode = OcrMode.AUTO
) -> PageContent:
    """Extract the content of one PDF page.

    ocr controls optical character recognition (see OcrMode): in AUTO a page
    that looks scanned has its image read as text; FORCE reads every page that
    way; OFF never does. A page that OCR finds to be a picture rather than text
    keeps its image, and one whose text runs sideways or upside down is turned
    upright.
    """
    links = uri_links(page)
    spans, icons, image_blocks, rotated = read_text(page, links)
    spans.extend(link_markers(spans, icons, links, config))
    pictures = [p for p in (extract_picture(page, b, config) for b in image_blocks) if p]

    drawings = page.get_drawings()
    rules = apply_underlines(spans, find_rules(drawings, config))
    tables = find_tables(page, spans, find_edges(drawings, config), config)
    if tables:
        spans = [s for s in spans if not any(contains_span(t, s) for t in tables)]
        rules = [r for r in rules if not any(contains_rule(t, r, config) for t in tables)]
        rotated = place_in_cells(tables, rotated)

    width, height = page.rect.width, page.rect.height
    if should_ocr(ocr, _text_chars(spans, tables), pictures, page.rect, config):
        ensure_available(config.ocr_language)
        recognized = recognize_page(page, pictures, config)
    else:
        recognized = embedded_ocr(page, pictures, config)
    if recognized is not None:
        width, height = recognized.width, recognized.height
        spans, pictures = recognized.spans, recognized.pictures
        rules, tables, rotated = [], [], []

    return PageContent(
        width=width,
        height=height,
        spans=spans,
        rules=rules,
        pictures=pictures,
        tables=tables,
        rotated=rotated,
    )


def _text_chars(spans: list[Span], tables: list[TableBox]) -> int:
    """How many characters the page yields from its text layer."""
    total = sum(len(span.text.strip()) for span in spans)
    for table in tables:
        for cell in table.cells:
            total += sum(len(span.text.strip()) for span in cell.spans)
    return total
