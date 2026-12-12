"""Write analyzed pages to a .docx file with python-docx."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from itertools import groupby

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_LINE_SPACING, WD_PARAGRAPH_ALIGNMENT, WD_TAB_ALIGNMENT
from docx.image.exceptions import UnrecognizedImageError
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from lxml import etree

from pdf2doc.layout.analyze import (
    Block,
    PageLayout,
    Paragraph,
    PictureBlock,
    Row,
    RuleBlock,
    TableBlock,
)
from pdf2doc.layout.extract import Rule, Span

_ALIGNMENT = {
    "left": WD_PARAGRAPH_ALIGNMENT.LEFT,
    "center": WD_PARAGRAPH_ALIGNMENT.CENTER,
    "right": WD_PARAGRAPH_ALIGNMENT.RIGHT,
    "justify": WD_PARAGRAPH_ALIGNMENT.JUSTIFY,
}
_TAB_ALIGNMENT = {
    "left": WD_TAB_ALIGNMENT.LEFT,
    "center": WD_TAB_ALIGNMENT.CENTER,
    "right": WD_TAB_ALIGNMENT.RIGHT,
}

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
_TBLPR_AFTER_INDENT = (
    "w:tblBorders", "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook", "w:tblCaption",
    "w:tblDescription", "w:tblPrChange",
)  # fmt: skip


@dataclass(frozen=True)
class BodyFont:
    family: str
    size: float


@dataclass(frozen=True)
class Margins:
    left: float
    right: float
    top: float
    bottom: float


@dataclass(frozen=True)
class _Style:
    family: str
    size: float
    bold: bool
    italic: bool
    color: str | None
    underline: bool
    superscript: bool


def render(
    pages: list[PageLayout],
    margins: Margins,
    body: BodyFont,
    font_classes: dict[str, str],
    output_path: str,
) -> None:
    """Build the .docx for the analyzed pages and save it to output_path.

    font_classes maps each font family to Word's family class ("swiss",
    "roman", "modern") so a sensible fallback is used where it is missing.
    """
    document = Document()
    _set_defaults(document, body)
    _add_font_hints(document, font_classes)
    section = document.sections[0]
    previous_size = None

    for page in pages:
        size = (page.width, page.height)
        if previous_size is None:
            _set_geometry(section, size, margins)
        elif size != previous_size:
            section = document.add_section(WD_SECTION.NEW_PAGE)
            _set_geometry(section, size, margins)
        elif page.break_before and page.blocks:
            page.blocks[0].page_break_before = True
        elif page.break_before:
            document.add_paragraph().paragraph_format.page_break_before = True
        previous_size = size

        for block in page.blocks:
            _render_block(document, block, body, margins)

    body_element = document.element.body
    if len(body_element) < 2 or body_element[-2].tag == qn("w:tbl"):
        document.add_paragraph()
    document.save(output_path)


def _render_block(container, block: Block, body: BodyFont, margins: Margins) -> None:
    if isinstance(block, Paragraph):
        _render_paragraph(container, block, body)
    elif isinstance(block, TableBlock):
        _render_table(container, block, body, margins)
    elif isinstance(block, PictureBlock):
        _render_picture(container, block)
    elif isinstance(block, RuleBlock):
        _render_rule(container, block)


def _render_paragraph(container, block: Paragraph, body: BodyFont) -> None:
    paragraph = container.add_paragraph(style="List Bullet" if block.is_bullet else None)
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(block.space_before)
    fmt.space_after = Pt(0)
    fmt.line_spacing = Pt(block.line_pitch)
    fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    fmt.widow_control = False
    if block.is_bullet or block.left_indent:
        fmt.left_indent = Pt(block.left_indent)
    if block.is_bullet or block.first_line_indent:
        fmt.first_line_indent = Pt(block.first_line_indent)
    if block.alignment != "left":
        fmt.alignment = _ALIGNMENT[block.alignment]
    if block.page_break_before:
        fmt.page_break_before = True
    for tab in block.tab_stops:
        fmt.tab_stops.add_tab_stop(Pt(tab.position), _TAB_ALIGNMENT[tab.align])

    _write_text(paragraph, block.rows, body)

    if block.is_bullet:
        _disable_contextual_spacing(paragraph)
    if block.border is not None:
        _bottom_border(paragraph, block.border, block.border_space)


def _write_text(paragraph, rows: list[Row], body: BodyFont) -> None:
    pieces = list(_pieces(rows, body))
    for link, group in groupby(pieces, key=lambda piece: piece[2]):
        target = _hyperlink(paragraph, link) if link else None
        for style, runs in groupby(group, key=lambda piece: piece[1]):
            _add_run(paragraph, "".join(text for text, _, _ in runs), style, body, target)


def _pieces(rows: list[Row], body: BodyFont):
    """Yield (text, style, link) for every piece of text, including the spaces
    and tabs that the PDF expressed only as gaps between spans."""
    previous: Span | None = None
    emitted = ""
    for row_index, row in enumerate(rows):
        families = _row_families(row, body)
        for seg_index, segment in enumerate(row.segments):
            for span_index, span in enumerate(segment.spans):
                text = span.text
                if span_index == 0:
                    text = text.lstrip()
                if span_index == len(segment.spans) - 1:
                    text = text.rstrip()
                if not text:
                    continue

                separator = ""
                if previous is not None:
                    if span_index == 0 and seg_index > 0:
                        separator = "\t"
                    elif span_index == 0 and row_index > 0:
                        separator = "" if emitted.endswith(("-", " ")) else " "
                    elif _needs_space(previous, span, emitted, text):
                        separator = " "
                if separator:
                    family = families.get(id(previous), body.family)
                    link = previous.link if previous.link == span.link else None
                    yield separator, _style(previous, family), link

                yield text, _style(span, families[id(span)]), span.link
                previous, emitted = span, text


def _row_families(row: Row, body: BodyFont) -> dict[int, str]:
    """Font family per span; symbol-font glyphs borrow their neighbour's."""
    spans = [span for segment in row.segments for span in segment.spans]
    text_families = [s.font.family for s in spans if not s.font.is_symbol]
    fallback = text_families[0] if text_families else body.family
    families: dict[int, str] = {}
    last = fallback
    for span in spans:
        if not span.font.is_symbol:
            last = span.font.family
        families[id(span)] = last
    return families


def _needs_space(previous: Span, span: Span, emitted: str, text: str) -> bool:
    if emitted.endswith((" ", "\t")) or text.startswith(" "):
        return False
    return span.x0 - previous.x1 > 0.15 * min(previous.size, span.size)


def _style(span: Span, family: str) -> _Style:
    return _Style(
        family=family,
        size=_half_point(span.size),
        bold=span.font.bold,
        italic=span.font.italic,
        color=span.color,
        underline=span.underline,
        superscript=span.superscript,
    )


def _add_run(paragraph, text: str, style: _Style, body: BodyFont, hyperlink) -> None:
    run = paragraph.add_run(text)
    font = run.font
    if style.family != body.family:
        font.name = style.family
        rfonts = run._r.get_or_add_rPr().get_or_add_rFonts()
        rfonts.set(qn("w:eastAsia"), style.family)
        rfonts.set(qn("w:cs"), style.family)
    if style.size != _half_point(body.size):
        font.size = Pt(style.size)
    if style.bold:
        font.bold = True
    if style.italic:
        font.italic = True
    if style.color:
        font.color.rgb = RGBColor.from_string(style.color)
    if style.underline:
        font.underline = True
    if style.superscript:
        font.superscript = True
    if hyperlink is not None:
        hyperlink.append(run._r)


def _hyperlink(paragraph, url: str):
    relationship_id = paragraph.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relationship_id)
    paragraph._p.append(hyperlink)
    return hyperlink


def _render_table(document, block: TableBlock, body: BodyFont, margins: Margins) -> None:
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
    widths = [Pt(b - a) for a, b in zip(box.col_edges, box.col_edges[1:])]
    for row_index, row in enumerate(table.rows):
        row.height = Pt(box.row_edges[row_index + 1] - box.row_edges[row_index])
        row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        for col_index, cell in enumerate(row.cells):
            cell.width = widths[col_index]
    _set_table_indent(table, max(0.0, box.x0 - margins.left))

    for cell in box.cells:
        target = table.cell(cell.row, cell.col)
        if cell.row_span > 1 or cell.col_span > 1:
            corner = table.cell(cell.row + cell.row_span - 1, cell.col + cell.col_span - 1)
            target = target.merge(corner)
        paragraphs = block.cells.get((cell.row, cell.col), [])
        for paragraph in paragraphs:
            _render_paragraph(target, paragraph, body)
        if paragraphs and not target.paragraphs[0].text:
            target._tc.remove(target.paragraphs[0]._p)


def _render_picture(document, block: PictureBlock) -> None:
    paragraph = document.add_paragraph()
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(block.space_before)
    fmt.space_after = Pt(0)
    if block.left_indent:
        fmt.left_indent = Pt(block.left_indent)
    if block.page_break_before:
        fmt.page_break_before = True
    picture = block.picture
    try:
        paragraph.add_run().add_picture(
            BytesIO(picture.data),
            width=Pt(picture.x1 - picture.x0),
            height=Pt(picture.y1 - picture.y0),
        )
    except UnrecognizedImageError:
        return


def _render_rule(document, block: RuleBlock) -> None:
    paragraph = document.add_paragraph()
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(block.space_before)
    fmt.space_after = Pt(0)
    fmt.line_spacing = Pt(1)
    fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    if block.left_indent:
        fmt.left_indent = Pt(block.left_indent)
    if block.right_indent:
        fmt.right_indent = Pt(block.right_indent)
    if block.page_break_before:
        fmt.page_break_before = True
    _bottom_border(paragraph, block.rule, 0.0)


def _bottom_border(paragraph, rule: Rule, space: float) -> None:
    border = OxmlElement("w:bottom")
    border.set(qn("w:val"), "single")
    border.set(qn("w:sz"), str(min(96, max(2, round(rule.thickness * 8)))))
    border.set(qn("w:space"), str(round(space)))
    border.set(qn("w:color"), rule.color or "auto")
    borders = OxmlElement("w:pBdr")
    borders.append(border)
    paragraph._p.get_or_add_pPr().insert_element_before(borders, *_PPR_AFTER_BORDER)


def _disable_contextual_spacing(paragraph) -> None:
    element = OxmlElement("w:contextualSpacing")
    element.set(qn("w:val"), "0")
    paragraph._p.get_or_add_pPr().insert_element_before(element, *_PPR_AFTER_CONTEXTUAL)


def _set_table_indent(table, indent: float) -> None:
    element = OxmlElement("w:tblInd")
    element.set(qn("w:w"), str(round(indent * 20)))
    element.set(qn("w:type"), "dxa")
    table._tbl.tblPr.insert_element_before(element, *_TBLPR_AFTER_INDENT)


def _set_defaults(document, body: BodyFont) -> None:
    styles = document.styles.element
    for rfonts in styles.xpath("w:docDefaults/w:rPrDefault/w:rPr/w:rFonts"):
        for attribute in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            rfonts.attrib.pop(qn(attribute), None)
        for attribute in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rfonts.set(qn(attribute), body.family)
    for spacing in styles.xpath("w:docDefaults/w:pPrDefault/w:pPr/w:spacing"):
        spacing.set(qn("w:after"), "0")
        spacing.set(qn("w:line"), "240")
        spacing.set(qn("w:lineRule"), "auto")

    normal = document.styles["Normal"]
    normal.font.name = body.family
    normal.font.size = Pt(_half_point(body.size))


def _add_font_hints(document, font_classes: dict[str, str]) -> None:
    """Declare each font's family class in fontTable.xml. python-docx exposes
    this part only as raw bytes, so it is parsed, extended, and re-serialized."""
    part = document.part.part_related_by(RELATIONSHIP_TYPE.FONT_TABLE)
    fonts = parse_xml(part.blob)
    declared = {font.get(qn("w:name")) for font in fonts.iterchildren(qn("w:font"))}
    for family, font_class in sorted(font_classes.items()):
        if family in declared:
            continue
        font = OxmlElement("w:font")
        font.set(qn("w:name"), family)
        family_class = OxmlElement("w:family")
        family_class.set(qn("w:val"), font_class)
        pitch = OxmlElement("w:pitch")
        pitch.set(qn("w:val"), "fixed" if font_class == "modern" else "variable")
        font.append(family_class)
        font.append(pitch)
        fonts.append(font)
    part._blob = etree.tostring(fonts, xml_declaration=True, encoding="UTF-8", standalone=True)


def _set_geometry(section, size: tuple[float, float], margins: Margins) -> None:
    width, height = size
    section.orientation = WD_ORIENT.LANDSCAPE if width > height else WD_ORIENT.PORTRAIT
    section.page_width = Pt(width)
    section.page_height = Pt(height)
    section.left_margin = Pt(margins.left)
    section.right_margin = Pt(margins.right)
    section.top_margin = Pt(margins.top)
    section.bottom_margin = Pt(margins.bottom)
    section.header_distance = Pt(min(margins.top, 18.0))
    section.footer_distance = Pt(min(margins.bottom, 18.0))


def _half_point(size: float) -> float:
    return round(size * 2) / 2
