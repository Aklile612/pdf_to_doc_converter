from __future__ import annotations

import pymupdf
import pytest
from docx import Document
from docx.enum.text import WD_LINE_SPACING, WD_PARAGRAPH_ALIGNMENT, WD_TAB_ALIGNMENT
from docx.oxml.ns import qn

from pdf2doc.engine import convert
from pdf2doc.layout.fonts import clean_text, resolve_font

LEFT, RIGHT, SIZE, PITCH = 72.0, 540.0, 11.0, 14.0
LOREM = (
    "Layout reconstruction keeps the structure of the source document intact so that "
    "the converted file reads naturally, wraps where it should, and remains easy to edit "
    "after conversion without fighting stray breaks, tables, or columns."
)


def _width(text: str, font: str = "helv") -> float:
    return pymupdf.get_text_length(text, fontname=font, fontsize=SIZE)


def _wrap(text: str, width: float) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and _width(candidate) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    return [*lines, current]


def _build(tmp_path, draw, pages: int = 1) -> str:
    path = tmp_path / "input.pdf"
    doc = pymupdf.open()
    for index in range(pages):
        draw(doc.new_page(width=612, height=792), index)
    doc.save(path)
    doc.close()
    return str(path)


def _convert(pdf_path: str, tmp_path) -> Document:
    output = str(tmp_path / "output.docx")
    convert(pdf_path, output)
    return Document(output)


def _paragraphs(document: Document):
    return [p for p in document.paragraphs if p.text.strip()]


def test_row_with_right_aligned_text_becomes_one_paragraph_with_right_tab(tmp_path):
    def draw(page, _):
        for y, title, date in ((100, "Senior Engineer", "2020 - Present"), (114, "Acme", "Remote")):
            page.insert_text((LEFT, y), title, fontname="hebo", fontsize=SIZE)
            page.insert_text((RIGHT - _width(date), y), date, fontname="helv", fontsize=SIZE)

    paragraphs = _paragraphs(_convert(_build(tmp_path, draw), tmp_path))

    assert [p.text for p in paragraphs] == ["Senior Engineer\t2020 - Present", "Acme\tRemote"]
    tab = paragraphs[0].paragraph_format.tab_stops[0]
    assert tab.alignment == WD_TAB_ALIGNMENT.RIGHT
    assert tab.position.pt == pytest.approx(RIGHT - LEFT, abs=1.0)
    assert paragraphs[0].runs[0].bold is True


def test_bullet_with_wrapped_lines_becomes_one_list_paragraph_with_hanging_indent(tmp_path):
    text_x = LEFT + 22
    lines = _wrap(LOREM, RIGHT - text_x)

    def draw(page, _):
        page.insert_text((LEFT, 80), "Intro line", fontsize=SIZE)
        page.insert_text((LEFT + 10, 100), "•", fontsize=SIZE)
        for i, line in enumerate(lines):
            page.insert_text((text_x, 100 + i * PITCH), line, fontsize=SIZE)

    paragraphs = _paragraphs(_convert(_build(tmp_path, draw), tmp_path))
    bullet = paragraphs[1]

    assert len(lines) >= 2
    assert bullet.style.name == "List Bullet"
    assert bullet.text == " ".join(lines)
    assert bullet.paragraph_format.left_indent.pt == pytest.approx(22, abs=1.0)
    assert bullet.paragraph_format.first_line_indent.pt == pytest.approx(-12, abs=1.5)


def test_wrapped_lines_merge_into_one_paragraph_with_exact_line_pitch(tmp_path):
    lines = _wrap(LOREM, RIGHT - LEFT)

    def draw(page, _):
        for i, line in enumerate(lines):
            page.insert_text((LEFT, 100 + i * PITCH), line, fontsize=SIZE)
        page.insert_text((LEFT, 100 + len(lines) * PITCH + 20), "Next paragraph.", fontsize=SIZE)

    paragraphs = _paragraphs(_convert(_build(tmp_path, draw), tmp_path))

    assert [p.text for p in paragraphs] == [" ".join(lines), "Next paragraph."]
    fmt = paragraphs[0].paragraph_format
    assert fmt.line_spacing_rule == WD_LINE_SPACING.EXACTLY
    assert fmt.line_spacing.pt == pytest.approx(PITCH, abs=0.1)
    assert paragraphs[1].paragraph_format.space_before.pt > 10


def test_justified_paragraph_is_detected(tmp_path):
    def draw(page, _):
        rect = pymupdf.Rect(LEFT, 90, RIGHT, 300)
        page.insert_textbox(rect, LOREM * 2, fontsize=SIZE, align=pymupdf.TEXT_ALIGN_JUSTIFY)

    paragraphs = _paragraphs(_convert(_build(tmp_path, draw), tmp_path))

    assert len(paragraphs) == 1
    assert paragraphs[0].paragraph_format.alignment == WD_PARAGRAPH_ALIGNMENT.JUSTIFY


def test_centered_title_is_center_aligned(tmp_path):
    title = "Quarterly Report"

    def draw(page, _):
        page.insert_text(((LEFT + RIGHT - _width(title)) / 2, 100), title, fontsize=SIZE)
        page.insert_text((LEFT, 130), "Body text starts at the margin.", fontsize=SIZE)
        page.insert_text((RIGHT - _width("End"), 150), "End", fontsize=SIZE)

    paragraphs = _paragraphs(_convert(_build(tmp_path, draw), tmp_path))

    assert paragraphs[0].paragraph_format.alignment == WD_PARAGRAPH_ALIGNMENT.CENTER


def test_rule_under_heading_becomes_bottom_border(tmp_path):
    def draw(page, _):
        page.insert_text((LEFT, 100), "Experience", fontsize=14)
        page.draw_line((LEFT, 105), (RIGHT, 105), width=0.5)
        page.insert_text((LEFT, 125), "Details follow here.", fontsize=SIZE)

    document = _convert(_build(tmp_path, draw), tmp_path)
    heading = _paragraphs(document)[0]

    border = heading._p.pPr.find(qn("w:pBdr")).find(qn("w:bottom"))
    assert heading.text == "Experience"
    assert border.get(qn("w:val")) == "single"
    assert len(document.paragraphs) == 2


def test_link_becomes_clickable_hyperlink(tmp_path):
    def draw(page, _):
        page.insert_text((LEFT, 100), "Visit example.com today", fontsize=SIZE)
        start = LEFT + _width("Visit ")
        rect = pymupdf.Rect(start, 90, start + _width("example.com"), 103)
        page.insert_link({"kind": pymupdf.LINK_URI, "from": rect, "uri": "https://example.com"})

    document = _convert(_build(tmp_path, draw), tmp_path)
    paragraph = _paragraphs(document)[0]
    hyperlink = paragraph._p.find(qn("w:hyperlink"))

    assert hyperlink is not None
    assert document.part.rels[hyperlink.get(qn("r:id"))].target_ref == "https://example.com"
    assert "".join(t.text for t in hyperlink.iter(qn("w:t"))) == "example.com"


def test_bordered_table_becomes_word_table(tmp_path):
    xs, ys = (LEFT, 250, 430), (100, 125, 150)

    def draw(page, _):
        for x in xs:
            page.draw_line((x, ys[0]), (x, ys[-1]))
        for y in ys:
            page.draw_line((xs[0], y), (xs[-1], y))
        for row, y in enumerate(ys[:-1]):
            for col, x in enumerate(xs[:-1]):
                page.insert_text((x + 6, y + 17), f"r{row}c{col}", fontsize=SIZE)

    document = _convert(_build(tmp_path, draw), tmp_path)

    assert len(document.tables) == 1
    table = document.tables[0]
    assert [[cell.text for cell in row.cells] for row in table.rows] == [
        ["r0c0", "r0c1"],
        ["r1c0", "r1c1"],
    ]


def test_page_ended_early_gets_a_hard_page_break(tmp_path):
    def draw(page, index):
        page.insert_text((LEFT, 100), f"Page {index + 1} text", fontsize=SIZE)

    paragraphs = _paragraphs(_convert(_build(tmp_path, draw, pages=2), tmp_path))

    assert [p.text for p in paragraphs] == ["Page 1 text", "Page 2 text"]
    assert paragraphs[1].paragraph_format.page_break_before is True


def test_paragraph_split_across_full_pages_is_rejoined_without_hard_break(tmp_path):
    lines = _wrap(" ".join([LOREM] * 20), RIGHT - LEFT)
    per_page = 48

    def draw(page, index):
        for i, line in enumerate(lines[index * per_page : (index + 1) * per_page]):
            page.insert_text((LEFT, 72 + i * PITCH), line, fontsize=SIZE)

    assert len(lines) > per_page
    paragraphs = _paragraphs(_convert(_build(tmp_path, draw, pages=2), tmp_path))

    assert len(paragraphs) == 1
    assert paragraphs[0].text == " ".join(lines)
    assert not paragraphs[0].paragraph_format.page_break_before


def test_layout_output_has_single_section_and_no_phantom_tables(tmp_path, multi_page_pdf):
    document = _convert(multi_page_pdf, tmp_path)

    assert len(document.sections) == 1
    assert document.tables == []
    assert [p.text for p in _paragraphs(document)] == [
        "Page 1 content",
        "Page 2 content",
        "Page 3 content",
    ]


@pytest.mark.parametrize(
    ("pdf_name", "family", "bold", "italic"),
    [
        ("ABCDEF+Lato-BoldItalic", "Lato", True, True),
        ("TimesNewRomanPS-BoldMT", "Times New Roman", True, False),
        ("ArialMT", "Arial", False, False),
        ("Helvetica-Oblique", "Arial", False, True),
        ("OpenSans-Regular", "Open Sans", False, False),
        ("CMR10", "Latin Modern Roman", False, False),
        ("CMBX12", "Latin Modern Roman", True, False),
    ],
)
def test_resolve_font_maps_pdf_names_to_word_families(pdf_name, family, bold, italic):
    font = resolve_font(pdf_name, 0)

    assert (font.family, font.bold, font.italic) == (family, bold, italic)


def test_resolve_font_flags_icon_and_symbol_fonts():
    assert resolve_font("XBPWFD+FontAwesome5Free-Solid", 0).is_icon
    assert resolve_font("CMSY10", 0).is_symbol
    assert not resolve_font("Lato-Regular", 0).is_icon


def test_font_class_guides_fallback_choice():
    assert resolve_font("Lato-Regular", 4).font_class == "swiss"
    assert resolve_font("CourierNewPSMT", 0).font_class == "modern"
    assert resolve_font("Garamond", 4).font_class == "roman"


def test_clean_text_drops_private_use_and_control_characters():
    assert clean_text("ab\x83c\x00d") == "abcd"
