"""Empty paragraphs that hold the space above tables."""

from __future__ import annotations

from docx.enum.text import WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Pt


def space_above(document, space: float, page_break: bool) -> None:
    """Add an empty paragraph as tall as space, for a block that cannot hold
    space or a page break itself, such as a table. One also goes right after
    a table, since Word joins two tables with nothing between them."""
    body = document.element.body
    follows_table = len(body) >= 2 and body[-2].tag == qn("w:tbl")
    if not (page_break or space >= 1.0 or follows_table):
        return
    spacer = document.add_paragraph()
    fmt = spacer.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    fmt.line_spacing = Pt(max(space, 1.0))
    fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    fmt.page_break_before = page_break or None
