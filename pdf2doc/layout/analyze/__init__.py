"""Step 2: rebuild paragraphs, tables, rules, and pictures from extracted page
content, and decide how pages flow into each other."""

from __future__ import annotations

from pdf2doc.layout.analyze.floats import float_pictures
from pdf2doc.layout.analyze.pagination import Extent, bottom_margin, page_extent, paginate
from pdf2doc.layout.analyze.paragraphs import build_paragraphs
from pdf2doc.layout.analyze.rows import build_rows
from pdf2doc.layout.analyze.rules import attach_rules
from pdf2doc.layout.analyze.spacing import assign_spacing
from pdf2doc.layout.analyze.tables import table_block
from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.model import Block, PageContent, PageLayout, PictureBlock, RotatedTextBlock

__all__ = [
    "Extent",
    "assign_spacing",
    "bottom_margin",
    "layout_page",
    "page_extent",
    "paginate",
]


def layout_page(
    content: PageContent, left: float, right: float, config: LayoutConfig
) -> PageLayout:
    """Turn one page's content into blocks in reading order, for the text area
    between left and right.

    Spacing is assigned separately (assign_spacing) once the document's top
    margin is known.
    """
    rows = build_rows(content.spans, config)
    inline = float_pictures(content.pictures, rows, config)
    paragraphs = build_paragraphs(rows, left, right, config)
    rule_blocks = attach_rules(paragraphs, content.rules, left, right, config)
    tables = [table_block(table, config) for table in content.tables]
    pictures = [PictureBlock(p, left_indent=max(0.0, p.x0 - left)) for p in inline]
    rotated = [
        RotatedTextBlock(line, left_indent=max(0.0, line.x0 - left)) for line in content.rotated
    ]

    blocks: list[Block] = [*paragraphs, *rule_blocks, *tables, *pictures, *rotated]
    blocks.sort(key=lambda b: b.top)
    return PageLayout(width=content.width, height=content.height, blocks=blocks)
