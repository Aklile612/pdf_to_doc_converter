"""Vertical placement of blocks.

Each block has an ideal top taken from the PDF and a height it will occupy in
Word. Its space-before is the gap between a running cursor and that ideal top,
which keeps every block where the PDF put it without accumulating drift.
"""

from __future__ import annotations

from pdf2doc.layout.model import Block, Paragraph, TableBlock


def assign_spacing(blocks: list[Block], top: float) -> None:
    """Set each block's space-before so it lands at its PDF position."""
    cursor = top
    for block in blocks:
        start = max(cursor, block.top)
        block.space_before = start - cursor
        cursor = start + block.height


def first_line_height(block: Block) -> float:
    """Vertical space the first line of block needs to fit on a page."""
    if isinstance(block, Paragraph):
        return block.line_pitch
    if isinstance(block, TableBlock):
        return block.table.row_edges[1] - block.table.row_edges[0]
    return block.height
