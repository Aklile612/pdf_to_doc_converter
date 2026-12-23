"""Run the layout steps: extract → analyze → paginate → render."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from typing import BinaryIO

import pymupdf

from pdf2doc.layout.analyze import (
    assign_spacing,
    bottom_margin,
    layout_page,
    page_extent,
    paginate,
)
from pdf2doc.layout.analyze.pagination import DEFAULT_MARGIN
from pdf2doc.layout.config import DEFAULT_CONFIG, LayoutConfig
from pdf2doc.layout.extract import OcrMode, read_info
from pdf2doc.layout.model import (
    BodyFont,
    DocumentSetup,
    Margins,
    PageContent,
    PageCounts,
    Section,
    Span,
)
from pdf2doc.layout.parallel import extract_contents
from pdf2doc.layout.render import render

_DEFAULT_BODY = BodyFont(family="Calibri", size=11.0)


def build_docx(
    document: pymupdf.Document,
    page_indexes: Sequence[int],
    output: str | BinaryIO,
    config: LayoutConfig = DEFAULT_CONFIG,
    ocr: OcrMode = OcrMode.AUTO,
    workers: int = 1,
    source: str | bytes | None = None,
    password: str | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> PageCounts:
    """Convert the given pages of document to output (a path or a writable
    binary stream); return the page counts. ocr controls OCR (see OcrMode).

    With workers > 1 and source (the PDF's path or bytes) given, the pages are
    extracted in that many worker processes, which speeds up long documents;
    the output is identical to a single-process run. on_progress, if given, is
    called as pages are extracted (see layout.parallel.extract_contents)."""
    contents = extract_contents(
        document, page_indexes, config, ocr, workers, source, password, on_progress
    )
    sections = [_layout_section(run, config) for run in _same_size_runs(contents)]
    setup = DocumentSetup(
        body=_body_font(contents),
        font_classes=_font_classes(contents),
        info=read_info(document),
    )
    render(sections, setup, output, config)
    return PageCounts(len(contents), ocr=sum(content.from_ocr for content in contents))


def _same_size_runs(contents: list[PageContent]) -> list[list[PageContent]]:
    """Split the pages into runs of consecutive pages of the same size."""
    runs: list[list[PageContent]] = []
    for content in contents:
        if runs and (runs[-1][0].width, runs[-1][0].height) == (content.width, content.height):
            runs[-1].append(content)
        else:
            runs.append([content])
    return runs


def _layout_section(contents: list[PageContent], config: LayoutConfig) -> Section:
    """Lay out consecutive pages of one size, with margins taken from where
    their content sits."""
    extents = [page_extent(content) for content in contents]
    found = [extent for extent in extents if extent is not None]
    left = max(0.0, min((e.left for e in found), default=DEFAULT_MARGIN))
    right_gap = max(0.0, min((e.right_gap for e in found), default=DEFAULT_MARGIN))

    pages = [layout_page(c, left, c.width - right_gap, config) for c in contents]
    first_tops = [page.blocks[0].top for page in pages if page.blocks]
    top = max(0.0, min(first_tops)) if first_tops else DEFAULT_MARGIN
    for page in pages:
        assign_spacing(page.blocks, top)

    bottom = bottom_margin(extents, config)
    paginate(pages, extents, bottom, right_gap, config)
    return Section(pages=pages, margins=Margins(left, right_gap, top, bottom))


def _all_spans(content: PageContent) -> Iterator[Span]:
    """Every span on the page, including the text inside table cells."""
    yield from content.spans
    for table in content.tables:
        for cell in table.all_cells():
            yield from cell.spans


def _body_font(contents: list[PageContent]) -> BodyFont:
    """The font family and size that cover the most text."""
    weights: Counter[tuple[str, float]] = Counter()
    for content in contents:
        for span in _all_spans(content):
            if not span.font.is_symbol:
                weights[(span.font.family, round(span.size * 2) / 2)] += len(span.text)
    if not weights:
        return _DEFAULT_BODY
    (family, size), _ = weights.most_common(1)[0]
    return BodyFont(family=family, size=size)


def _font_classes(contents: list[PageContent]) -> dict[str, str]:
    classes: dict[str, str] = {}
    for content in contents:
        for span in _all_spans(content):
            if not span.font.is_symbol:
                classes.setdefault(span.font.family, span.font.font_class)
    return classes
