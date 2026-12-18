"""WordprocessingML elements that python-docx has no API for."""

from __future__ import annotations

from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from pdf2doc.layout.model import Rule

# Word rejects documents whose pPr/tblPr children are out of schema order, so
# hand-built elements are inserted before whichever of these already exist.
_PPR_AFTER_BORDER = (
    "w:shd", "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap",
    "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi",
    "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing",
    "w:mirrorIndents", "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment",
    "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr",
    "w:pPrChange",
)  # fmt: skip
_PPR_AFTER_CONTEXTUAL = _PPR_AFTER_BORDER[_PPR_AFTER_BORDER.index("w:mirrorIndents") :]
_RPR_AFTER_SPACING = (
    "w:w", "w:kern", "w:position", "w:sz", "w:szCs", "w:highlight", "w:u", "w:effect",
    "w:bdr", "w:shd", "w:fitText", "w:vertAlign", "w:rtl", "w:cs", "w:em", "w:lang",
    "w:eastAsianLayout", "w:specVanish", "w:oMath",
)  # fmt: skip
_TBLPR_AFTER_INDENT = (
    "w:tblBorders", "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook", "w:tblCaption",
    "w:tblDescription", "w:tblPrChange",
)  # fmt: skip


def bottom_border(paragraph, rule: Rule, space: float) -> None:
    """Draw rule as the paragraph's bottom border, space points below its text."""
    border = OxmlElement("w:bottom")
    border.set(qn("w:val"), "single")
    border.set(qn("w:sz"), str(min(96, max(2, round(rule.thickness * 8)))))
    border.set(qn("w:space"), str(round(space)))
    border.set(qn("w:color"), rule.color or "auto")
    borders = OxmlElement("w:pBdr")
    borders.append(border)
    paragraph._p.get_or_add_pPr().insert_element_before(borders, *_PPR_AFTER_BORDER)


def disable_contextual_spacing(paragraph) -> None:
    """Keep the paragraph's own spacing even next to paragraphs of the same style."""
    element = OxmlElement("w:contextualSpacing")
    element.set(qn("w:val"), "0")
    paragraph._p.get_or_add_pPr().insert_element_before(element, *_PPR_AFTER_CONTEXTUAL)


def character_spacing(run, points: float) -> None:
    """Add points of space after each character of the run; negative condenses."""
    element = OxmlElement("w:spacing")
    element.set(qn("w:val"), str(round(points * 20)))
    run._r.get_or_add_rPr().insert_element_before(element, *_RPR_AFTER_SPACING)


def cell_text_direction(cell, value: str) -> None:
    """Turn the cell's text to read vertically, e.g. "btLr" (bottom-to-top) or
    "tbRl" (top-to-bottom)."""
    element = OxmlElement("w:textDirection")
    element.set(qn("w:val"), value)
    cell._tc.get_or_add_tcPr().append(element)


def set_table_indent(table, indent: float) -> None:
    element = OxmlElement("w:tblInd")
    element.set(qn("w:w"), str(round(indent * 20)))
    element.set(qn("w:type"), "dxa")
    table._tbl.tblPr.insert_element_before(element, *_TBLPR_AFTER_INDENT)


def half_point(size: float) -> float:
    """Round a font size to the half points Word stores."""
    return round(size * 2) / 2
