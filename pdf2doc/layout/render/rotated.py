"""Rotated text, drawn in a one-cell table so Word turns the glyphs to read in
the PDF's direction. Word can rotate a cell's text by 90 degrees either way;
text at other angles is kept upright so it is not lost."""

from __future__ import annotations

from docx.enum.table import WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_LINE_SPACING
from docx.shared import Pt

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.model import BodyFont, RotatedTextBlock
from pdf2doc.layout.render.oxml import cell_text_direction, set_table_indent
from pdf2doc.layout.render.text import render_runs

# Cell text direction that makes each rotation read in its PDF direction.
CELL_DIRECTION = {90: "btLr", 270: "tbRl"}


def render_rotated(document, block: RotatedTextBlock, body: BodyFont, config: LayoutConfig) -> None:
    line = block.line
    direction = CELL_DIRECTION.get(line.rotation)
    if direction is None:
        _render_upright(document, block, body)
        return

    _spacer(document, block)
    table = document.add_table(rows=1, cols=1)
    table.autofit = False
    cell = table.cell(0, 0)
    cell.width = Pt(max(1.0, line.x1 - line.x0))
    row = table.rows[0]
    row.height = Pt(max(1.0, line.y1 - line.y0))
    row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
    cell_text_direction(cell, direction)

    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    render_runs(paragraph, line.spans, body)
    set_table_indent(table, block.left_indent)


def _render_upright(document, block: RotatedTextBlock, body: BodyFont) -> None:
    """Text Word cannot turn (180 degrees or an odd angle) is kept horizontal,
    so it is present even though its direction is lost."""
    _spacer(document, block)
    paragraph = document.add_paragraph()
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    if block.left_indent:
        fmt.left_indent = Pt(block.left_indent)
    render_runs(paragraph, block.line.spans, body)


def _spacer(document, block: RotatedTextBlock) -> None:
    """An empty paragraph that carries the block's space-before and any page
    break, since a table cannot hold them itself."""
    if not (block.page_break_before or block.space_before >= 1.0):
        return
    spacer = document.add_paragraph()
    fmt = spacer.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    fmt.line_spacing = Pt(max(block.space_before, 1.0))
    fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    fmt.page_break_before = block.page_break_before or None
