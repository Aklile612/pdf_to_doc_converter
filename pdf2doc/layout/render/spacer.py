"""Empty paragraphs that hold the space above tables, and that Word needs
after a table at the end of a cell."""

from __future__ import annotations

from docx.enum.text import WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Pt


def space_above(document, space: float, page_break: bool) -> None:
    """Add an empty paragraph as tall as space, for a block that cannot hold
    space or a page break itself, such as a table. One also goes right after
    a table, since Word joins two tables with nothing between them.

    document is the document or a table cell."""
    if not (page_break or space >= 1.0 or ends_with_table(document)):
        return
    spacer = document.add_paragraph()
    fmt = spacer.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    fmt.line_spacing = Pt(max(space, 1.0))
    fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    fmt.page_break_before = page_break or None


def ends_with_table(container) -> bool:
    """Whether the last thing in container, the document or a table cell, is a
    table."""
    if hasattr(container, "_tc"):
        last = container._tc[-1]
    else:
        body = container.element.body
        last = body[-2] if len(body) >= 2 else None  # body[-1] is the section
    return last is not None and last.tag == qn("w:tbl")
