"""Bordered tables."""

from __future__ import annotations

from itertools import pairwise

from docx.enum.table import WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_LINE_SPACING
from docx.shared import Pt

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.model import BodyFont, Margins, TableBlock
from pdf2doc.layout.render.oxml import cell_text_direction, set_table_indent
from pdf2doc.layout.render.rotated import CELL_DIRECTION
from pdf2doc.layout.render.text import render_paragraph, render_runs


def render_table(
    document, block: TableBlock, body: BodyFont, margins: Margins, config: LayoutConfig
) -> None:
    box = block.table
    if block.page_break_before or block.space_before >= 1.0:
        spacer = document.add_paragraph()
        fmt = spacer.paragraph_format
        fmt.space_before = Pt(0)
        fmt.space_after = Pt(0)
        fmt.line_spacing = Pt(max(block.space_before, 1.0))
        fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        fmt.page_break_before = block.page_break_before or None

    row_count, col_count = len(box.row_edges) - 1, len(box.col_edges) - 1
    table = document.add_table(rows=row_count, cols=col_count)
    table.style = "Table Grid"
    table.autofit = False
    widths = [Pt(b - a) for a, b in pairwise(box.col_edges)]
    for row_index, row in enumerate(table.rows):
        row.height = Pt(box.row_edges[row_index + 1] - box.row_edges[row_index])
        row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        for col_index, cell in enumerate(row.cells):
            cell.width = widths[col_index]
    set_table_indent(table, max(0.0, box.x0 - margins.left))

    for cell in box.cells:
        target = table.cell(cell.row, cell.col)
        if cell.row_span > 1 or cell.col_span > 1:
            corner = table.cell(cell.row + cell.row_span - 1, cell.col + cell.col_span - 1)
            target = target.merge(corner)
        direction = CELL_DIRECTION.get(cell.rotation)
        if direction is not None:
            cell_text_direction(target, direction)
            render_runs(target.paragraphs[0], cell.spans, body)
            continue
        paragraphs = block.cells.get((cell.row, cell.col), [])
        for paragraph in paragraphs:
            render_paragraph(target, paragraph, body, config)
        if paragraphs and not target.paragraphs[0].text:
            target._tc.remove(target.paragraphs[0]._p)
