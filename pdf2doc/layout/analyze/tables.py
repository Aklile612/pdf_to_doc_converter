"""Lay out the text, and the tables, inside each table cell."""

from __future__ import annotations

from pdf2doc.layout.analyze.paragraphs import build_paragraphs
from pdf2doc.layout.analyze.rows import build_rows
from pdf2doc.layout.analyze.spacing import assign_spacing
from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.model import CELL_PADDING, Paragraph, TableBlock, TableBox, TableCell


def table_block(table: TableBox, config: LayoutConfig) -> TableBlock:
    # Vertical cells are drawn from their spans directly, so they are left out
    # of the horizontal paragraph layout here.
    cells = {
        (cell.row, cell.col): _cell_blocks(cell, config)
        for cell in table.cells
        if cell.rotation == 0
    }
    return TableBlock(table=table, cells=cells)


def _cell_blocks(cell: TableCell, config: LayoutConfig) -> list[Paragraph | TableBlock]:
    """The cell's paragraphs and the tables inside it, from top to bottom,
    each spaced to land where it is in the PDF."""
    left, right = cell.x0 + CELL_PADDING, cell.x1 - CELL_PADDING
    blocks: list[Paragraph | TableBlock] = [
        *build_paragraphs(build_rows(cell.spans, config), left, right, config),
        *(table_block(table, config) for table in cell.tables),
    ]
    blocks.sort(key=lambda block: block.top)
    assign_spacing(blocks, cell.y0)
    return blocks
