"""Layout reconstruction engine: PDF pages to an editable .docx that keeps
the source layout."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import pymupdf

from pdf2doc.layout.analyze import (
    PageLayout,
    assign_spacing,
    first_line_height,
    join_continuation,
    layout_page,
)
from pdf2doc.layout.extract import PageContent, extract_page
from pdf2doc.layout.render import BodyFont, Margins, render

_DEFAULT_MARGIN = 72.0
_DEFAULT_BODY = BodyFont(family="Calibri", size=11.0)
_MAX_BOTTOM_MARGIN = 72.0


@dataclass(frozen=True)
class _Extent:
    """Where a page's content sits: its left edge and its gaps to the right
    and bottom edges of the page."""

    left: float
    right_gap: float
    bottom_gap: float


def build_docx(document: pymupdf.Document, page_indexes: Sequence[int], output_path: str) -> int:
    """Convert the given pages of document to output_path; return the page count."""
    contents = [extract_page(document[index]) for index in page_indexes]
    extents = [_extent(content) for content in contents]
    found = [extent for extent in extents if extent is not None]
    left = max(0.0, min((e.left for e in found), default=_DEFAULT_MARGIN))
    right_gap = max(0.0, min((e.right_gap for e in found), default=_DEFAULT_MARGIN))

    pages = [layout_page(content, left, content.width - right_gap) for content in contents]
    first_tops = [page.blocks[0].top for page in pages if page.blocks]
    top = max(0.0, min(first_tops)) if first_tops else _DEFAULT_MARGIN
    for page in pages:
        assign_spacing(page.blocks, top)

    bottom = _bottom_margin(extents)
    _paginate(pages, extents, bottom, right_gap)

    margins = Margins(left, right_gap, top, bottom)
    render(pages, margins, _body_font(contents), _font_classes(contents), output_path)
    return len(pages)


def _paginate(
    pages: list[PageLayout], extents: list[_Extent | None], bottom: float, right_gap: float
) -> None:
    """Decide where Word needs a hard page break.

    The bottom margin matches the PDF's, so a page the PDF filled breaks in
    Word at the same place on its own, and wider fallback fonts just push
    text onward instead of leaving a near-empty page behind. A hard break is
    only needed where the PDF ended a page early on purpose, i.e. where the
    next page's first line would still have fit.
    """
    for index in range(1, len(pages)):
        previous, page, extent = pages[index - 1], pages[index], extents[index - 1]
        if not page.blocks or extent is None:
            page.break_before = True
            continue
        free_space = extent.bottom_gap - bottom
        page.break_before = free_space >= first_line_height(page.blocks[0])
        if not page.break_before:
            join_continuation(previous, page, previous.width - right_gap)


def _extent(content: PageContent) -> _Extent | None:
    boxes = [(s.x0, s.y0, s.x1, s.y1) for s in content.spans]
    boxes += [(r.x0, r.y, r.x1, r.y) for r in content.rules]
    boxes += [(p.x0, p.y0, p.x1, p.y1) for p in content.pictures]
    boxes += [(t.x0, t.y0, t.x1, t.y1) for t in content.tables]
    if not boxes:
        return None
    return _Extent(
        left=min(box[0] for box in boxes),
        right_gap=content.width - max(box[2] for box in boxes),
        bottom_gap=content.height - max(box[3] for box in boxes),
    )


def _bottom_margin(extents: list[_Extent | None]) -> float:
    """The PDF's bottom margin, judged from pages that continue onto another
    page (the last page is usually only partly filled)."""
    full_pages = [e for e in extents[:-1] if e is not None] or [e for e in extents if e]
    if not full_pages:
        return _DEFAULT_MARGIN
    return max(0.0, min(min(e.bottom_gap for e in full_pages), _MAX_BOTTOM_MARGIN))


def _body_font(contents: list[PageContent]) -> BodyFont:
    weights: Counter[tuple[str, float]] = Counter()
    for content in contents:
        for span in content.spans:
            if not span.font.is_symbol:
                weights[(span.font.family, round(span.size * 2) / 2)] += len(span.text)
    if not weights:
        return _DEFAULT_BODY
    (family, size), _ = weights.most_common(1)[0]
    return BodyFont(family=family, size=size)


def _font_classes(contents: list[PageContent]) -> dict[str, str]:
    classes: dict[str, str] = {}
    for content in contents:
        for span in content.spans:
            if not span.font.is_symbol:
                classes.setdefault(span.font.family, span.font.font_class)
    return classes
