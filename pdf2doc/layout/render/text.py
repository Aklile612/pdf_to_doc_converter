"""Paragraphs, their runs of formatted text, and hyperlinks."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import groupby

from docx.enum.text import WD_LINE_SPACING, WD_PARAGRAPH_ALIGNMENT, WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.model import BodyFont, FloatingPicture, Paragraph, Row, Span
from pdf2doc.layout.render.graphics import render_floating
from pdf2doc.layout.render.oxml import (
    bottom_border,
    character_spacing,
    disable_contextual_spacing,
    half_point,
)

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


@dataclass(frozen=True)
class _Style:
    family: str
    size: float
    bold: bool
    italic: bool
    color: str | None
    underline: bool
    superscript: bool
    spacing: float


def render_paragraph(container, block: Paragraph, body: BodyFont, config: LayoutConfig) -> None:
    """Add block to container (the document or a table cell)."""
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

    _write_text(paragraph, block.rows, body, config)

    if block.is_bullet:
        disable_contextual_spacing(paragraph)
    if block.border is not None:
        bottom_border(paragraph, block.border, block.border_space)


def render_runs(paragraph, spans: list[Span], body: BodyFont) -> None:
    """Add each span to paragraph as a styled run, for text that is not laid
    out as horizontal rows (a rotated label)."""
    for span in spans:
        if span.text:
            _add_run(paragraph, span.text, _style(span, span.font.family), body, None)


def _write_text(paragraph, rows: list[Row], body: BodyFont, config: LayoutConfig) -> None:
    pieces = _pieces(rows, body, config)
    for floating, items in groupby(pieces, key=lambda piece: isinstance(piece, FloatingPicture)):
        if floating:
            for picture in items:
                render_floating(paragraph, picture)
            continue
        for link, group in groupby(items, key=lambda piece: piece[2]):
            target = _hyperlink(paragraph, link) if link else None
            for style, runs in groupby(group, key=lambda piece: piece[1]):
                _add_run(paragraph, "".join(text for text, _, _ in runs), style, body, target)


def _pieces(rows: list[Row], body: BodyFont, config: LayoutConfig):
    """Yield (text, style, link) for every piece of text, including the spaces
    and tabs that the PDF expressed only as gaps between spans. A row's floating
    pictures come just before its first text, so each is anchored on the line
    beside it."""
    previous: Span | None = None
    emitted = ""
    for row_index, row in enumerate(rows):
        families = _row_families(row, body)
        floats = row.floats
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
                    elif _needs_space(previous, span, emitted, text, config):
                        separator = " "
                if separator:
                    family = families.get(id(previous), body.family)
                    link = previous.link if previous.link == span.link else None
                    yield separator, _style(previous, family), link

                yield from floats
                floats = []
                yield text, _style(span, families[id(span)]), span.link
                previous, emitted = span, text
        yield from floats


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


def _needs_space(previous: Span, span: Span, emitted: str, text: str, config: LayoutConfig) -> bool:
    if emitted.endswith((" ", "\t")) or text.startswith(" "):
        return False
    return span.x0 - previous.x1 > config.word_gap * min(previous.size, span.size)


def _style(span: Span, family: str) -> _Style:
    return _Style(
        family=family,
        size=half_point(span.size),
        bold=span.font.bold,
        italic=span.font.italic,
        color=span.color,
        underline=span.underline,
        superscript=span.superscript,
        spacing=round(span.spacing * 20) / 20,
    )


def _add_run(paragraph, text: str, style: _Style, body: BodyFont, hyperlink) -> None:
    run = paragraph.add_run(text)
    font = run.font
    if style.family != body.family:
        font.name = style.family
        rfonts = run._r.get_or_add_rPr().get_or_add_rFonts()
        rfonts.set(qn("w:eastAsia"), style.family)
        rfonts.set(qn("w:cs"), style.family)
    if style.size != half_point(body.size):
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
    if style.spacing:
        character_spacing(run, style.spacing)
    if hyperlink is not None:
        hyperlink.append(run._r)


def _hyperlink(paragraph, url: str):
    relationship_id = paragraph.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relationship_id)
    paragraph._p.append(hyperlink)
    return hyperlink
