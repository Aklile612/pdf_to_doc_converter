"""Bordered tables, and side-by-side columns laid out as a table without
borders."""

from __future__ import annotations

from itertools import pairwise

from docx.enum.table import WD_ROW_HEIGHT_RULE
from docx.shared import Pt

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.model import (
    BodyFont,
    ColumnsBlock,
    Margins,
    Paragraph,
    PictureBlock,
    RuleBlock,
    TableBlock,
)
from pdf2doc.layout.render.graphics import render_picture, render_rule
from pdf2doc.layout.render.oxml import cell_text_direction, remove_cell_margins, set_table_indent
from pdf2doc.layout.render.rotated import CELL_DIRECTION
from pdf2doc.layout.render.spacer import space_above
from pdf2doc.layout.render.text import render_paragraph, render_runs


def render_table(
    document, block: TableBlock, body: BodyFont, margins: Margins, config: LayoutConfig
) -> None:
    box = block.table
    space_above(document, block.space_before, block.page_break_before)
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


def render_columns(
    document, block: ColumnsBlock, body: BodyFont, margins: Margins, config: LayoutConfig
) -> None:
    """Lay the columns side by side in one table row without borders, so each
    keeps its own text and its place on the page."""
    space_above(document, block.space_before, block.page_break_before)
    table = document.add_table(rows=1, cols=len(block.columns))
    table.autofit = False
    set_table_indent(table, max(0.0, block.columns[0].x0 - margins.left))
    remove_cell_margins(table)
    for column, grid, cell in zip(block.columns, table.columns, table.rows[0].cells, strict=True):
        grid.width = cell.width = Pt(column.x1 - column.x0)
        for item in column.blocks:
            if isinstance(item, Paragraph):
                render_paragraph(cell, item, body, config)
            elif isinstance(item, PictureBlock):
                render_picture(cell, item)
            elif isinstance(item, RuleBlock):
                render_rule(cell, item)
        if column.blocks:
            cell._tc.remove(cell.paragraphs[0]._p)
