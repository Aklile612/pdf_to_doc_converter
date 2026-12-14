"""Step 1: read positioned text, rules, links, images, and tables from a PDF page."""

from __future__ import annotations

import pymupdf

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.extract.drawings import apply_underlines, find_edges, find_rules
from pdf2doc.layout.extract.images import extract_picture
from pdf2doc.layout.extract.metadata import read_info
from pdf2doc.layout.extract.ocr import (
    OcrMode,
    drop_background,
    ensure_available,
    ocr_page,
    should_ocr,
)
from pdf2doc.layout.extract.tables import contains_rule, contains_span, find_tables
from pdf2doc.layout.extract.text import link_markers, read_text, uri_links
from pdf2doc.layout.model import PageContent, Span, TableBox

__all__ = ["OcrMode", "extract_page", "read_info"]


def extract_page(
    page: pymupdf.Page, config: LayoutConfig, ocr: OcrMode = OcrMode.AUTO
) -> PageContent:
    """Extract the content of one PDF page.

    ocr controls optical character recognition (see OcrMode): in AUTO a page
    that looks scanned has its image read as text; FORCE reads every page that
    way; OFF never does.
    """
    links = uri_links(page)
    spans, icons, image_blocks = read_text(page, links)
    spans.extend(link_markers(spans, icons, links, config))
    pictures = [p for p in (extract_picture(page, b, config) for b in image_blocks) if p]

    drawings = page.get_drawings()
    rules = apply_underlines(spans, find_rules(drawings, config))
    tables = find_tables(page, spans, find_edges(drawings, config), config)
    if tables:
        spans = [s for s in spans if not any(contains_span(t, s) for t in tables)]
        rules = [r for r in rules if not any(contains_rule(t, r, config) for t in tables)]

    if should_ocr(ocr, _text_chars(spans, tables), pictures, page.rect, config):
        ensure_available()
        spans = ocr_page(page, config)
        pictures = drop_background(pictures, page.rect, config)
        rules, tables = [], []

    return PageContent(
        width=page.rect.width,
        height=page.rect.height,
        spans=spans,
        rules=rules,
        pictures=pictures,
        tables=tables,
    )


def _text_chars(spans: list[Span], tables: list[TableBox]) -> int:
    """How many characters the page yields from its text layer."""
    total = sum(len(span.text.strip()) for span in spans)
    for table in tables:
        for cell in table.cells:
            total += sum(len(span.text.strip()) for span in cell.spans)
    return total
