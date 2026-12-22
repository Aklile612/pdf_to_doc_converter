from __future__ import annotations

import pymupdf
import pytest
from docx import Document
from docx.enum.text import WD_LINE_SPACING, WD_PARAGRAPH_ALIGNMENT, WD_TAB_ALIGNMENT
from docx.oxml.ns import qn

from pdf2doc.api import convert
from tests.pdfs import LEFT, LOREM, PITCH, RIGHT, SIZE, build_pdf, text_width, wrap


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
            page.insert_text((RIGHT - text_width(date), y), date, fontname="helv", fontsize=SIZE)

    paragraphs = _paragraphs(_convert(build_pdf(tmp_path, draw), tmp_path))

    assert [p.text for p in paragraphs] == ["Senior Engineer\t2020 - Present", "Acme\tRemote"]
    tab = paragraphs[0].paragraph_format.tab_stops[0]
    assert tab.alignment == WD_TAB_ALIGNMENT.RIGHT
    assert tab.position.pt == pytest.approx(RIGHT - LEFT, abs=1.0)
    assert paragraphs[0].runs[0].bold is True


def test_bullet_with_wrapped_lines_becomes_one_list_paragraph_with_hanging_indent(tmp_path):
    text_x = LEFT + 22
    lines = wrap(LOREM, RIGHT - text_x)

    def draw(page, _):
        page.insert_text((LEFT, 80), "Intro line", fontsize=SIZE)
        page.insert_text((LEFT + 10, 100), "•", fontsize=SIZE)
        for i, line in enumerate(lines):
            page.insert_text((text_x, 100 + i * PITCH), line, fontsize=SIZE)

    paragraphs = _paragraphs(_convert(build_pdf(tmp_path, draw), tmp_path))
    bullet = paragraphs[1]

    assert len(lines) >= 2
    assert bullet.style.name == "List Bullet"
    assert bullet.text == " ".join(lines)
    assert bullet.paragraph_format.left_indent.pt == pytest.approx(22, abs=1.0)
    assert bullet.paragraph_format.first_line_indent.pt == pytest.approx(-12, abs=1.5)


def test_wrapped_lines_merge_into_one_paragraph_with_exact_line_pitch(tmp_path):
    lines = wrap(LOREM, RIGHT - LEFT)

    def draw(page, _):
        for i, line in enumerate(lines):
            page.insert_text((LEFT, 100 + i * PITCH), line, fontsize=SIZE)
        page.insert_text((LEFT, 100 + len(lines) * PITCH + 20), "Next paragraph.", fontsize=SIZE)

    paragraphs = _paragraphs(_convert(build_pdf(tmp_path, draw), tmp_path))

    assert [p.text for p in paragraphs] == [" ".join(lines), "Next paragraph."]
    fmt = paragraphs[0].paragraph_format
    assert fmt.line_spacing_rule == WD_LINE_SPACING.EXACTLY
    assert fmt.line_spacing.pt == pytest.approx(PITCH, abs=0.1)
    assert paragraphs[1].paragraph_format.space_before.pt > 10


def test_justified_paragraph_is_detected(tmp_path):
    def draw(page, _):
        rect = pymupdf.Rect(LEFT, 90, RIGHT, 300)
        page.insert_textbox(rect, LOREM * 2, fontsize=SIZE, align=pymupdf.TEXT_ALIGN_JUSTIFY)

    paragraphs = _paragraphs(_convert(build_pdf(tmp_path, draw), tmp_path))

    assert len(paragraphs) == 1
    assert paragraphs[0].paragraph_format.alignment == WD_PARAGRAPH_ALIGNMENT.JUSTIFY


def test_centered_title_is_center_aligned(tmp_path):
    title = "Quarterly Report"

    def draw(page, _):
        page.insert_text(((LEFT + RIGHT - text_width(title)) / 2, 100), title, fontsize=SIZE)
        page.insert_text((LEFT, 130), "Body text starts at the margin.", fontsize=SIZE)
        page.insert_text((RIGHT - text_width("End"), 150), "End", fontsize=SIZE)

    paragraphs = _paragraphs(_convert(build_pdf(tmp_path, draw), tmp_path))

    assert paragraphs[0].paragraph_format.alignment == WD_PARAGRAPH_ALIGNMENT.CENTER


def test_rule_under_heading_becomes_bottom_border(tmp_path):
    def draw(page, _):
        page.insert_text((LEFT, 100), "Experience", fontsize=14)
        page.draw_line((LEFT, 105), (RIGHT, 105), width=0.5)
        page.insert_text((LEFT, 125), "Details follow here.", fontsize=SIZE)

    document = _convert(build_pdf(tmp_path, draw), tmp_path)
    heading = _paragraphs(document)[0]

    border = heading._p.pPr.find(qn("w:pBdr")).find(qn("w:bottom"))
    assert heading.text == "Experience"
    assert border.get(qn("w:val")) == "single"
    assert len(document.paragraphs) == 2


def test_link_becomes_clickable_hyperlink(tmp_path):
    def draw(page, _):
        page.insert_text((LEFT, 100), "Visit example.com today", fontsize=SIZE)
        start = LEFT + text_width("Visit ")
        rect = pymupdf.Rect(start, 90, start + text_width("example.com"), 103)
        page.insert_link({"kind": pymupdf.LINK_URI, "from": rect, "uri": "https://example.com"})

    document = _convert(build_pdf(tmp_path, draw), tmp_path)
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

    document = _convert(build_pdf(tmp_path, draw), tmp_path)

    assert len(document.tables) == 1
    table = document.tables[0]
    assert [[cell.text for cell in row.cells] for row in table.rows] == [
        ["r0c0", "r0c1"],
        ["r1c0", "r1c1"],
    ]


def test_page_ended_early_gets_a_hard_page_break(tmp_path):
    def draw(page, index):
        page.insert_text((LEFT, 100), f"Page {index + 1} text", fontsize=SIZE)

    paragraphs = _paragraphs(_convert(build_pdf(tmp_path, draw, pages=2), tmp_path))

    assert [p.text for p in paragraphs] == ["Page 1 text", "Page 2 text"]
    assert paragraphs[1].paragraph_format.page_break_before is True


def test_paragraph_split_across_full_pages_is_rejoined_without_hard_break(tmp_path):
    lines = wrap(" ".join([LOREM] * 20), RIGHT - LEFT)
    per_page = 48

    def draw(page, index):
        for i, line in enumerate(lines[index * per_page : (index + 1) * per_page]):
            page.insert_text((LEFT, 72 + i * PITCH), line, fontsize=SIZE)

    assert len(lines) > per_page
    paragraphs = _paragraphs(_convert(build_pdf(tmp_path, draw, pages=2), tmp_path))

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


def test_pages_of_different_sizes_get_their_own_section_and_margins(tmp_path):
    pdf = tmp_path / "sizes.pdf"
    document = pymupdf.open()
    last_line = "Last line of a small page"
    small_width = round(40 + text_width(last_line))
    small = document.new_page(width=small_width, height=60)
    small.insert_text((20, 50), last_line, fontsize=SIZE)
    letter = document.new_page(width=612, height=792)
    letter.insert_text((LEFT, 90), "first line of a letter page", fontsize=SIZE)
    document.save(pdf)
    document.close()

    converted = _convert(str(pdf), tmp_path)

    assert [p.text for p in _paragraphs(converted)] == [
        "Last line of a small page",
        "first line of a letter page",
    ]
    geometry = [(round(s.page_width.pt), round(s.left_margin.pt)) for s in converted.sections]
    assert geometry == [(small_width, 20), (612, LEFT)]


def _opening_line() -> str:
    """The first line of the paragraph that starts above the picture."""
    return wrap(" ".join([LOREM] * 2), RIGHT - (LEFT + 152))[0]


def _picture_page(tmp_path, first_line_above: bool = False) -> str:
    """A picture at the left with lines of text beside it. With
    first_line_above, the paragraph starts on a line above the picture."""
    column = LEFT + 182
    text = " ".join([LOREM] * 2)
    opening = [_opening_line()] if first_line_above else []
    if opening:
        text = text[len(opening[0]) :].strip()
    lines = wrap(text, RIGHT - column)[:8]

    def draw(page, _):
        image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 170, 120), False)
        image.clear_with(120)
        page.insert_image(pymupdf.Rect(LEFT, 110, LEFT + 170, 230), pixmap=image)
        for line in opening:
            page.insert_text((column - 30, 122 - PITCH), line, fontsize=SIZE)
        for i, line in enumerate(lines):
            page.insert_text((column, 122 + i * PITCH), line, fontsize=SIZE)

    return build_pdf(tmp_path, draw)


def test_picture_with_text_beside_it_floats_at_its_pdf_position(tmp_path):
    document = _convert(_picture_page(tmp_path), tmp_path)

    (anchor,) = document.element.body.xpath(".//wp:anchor")
    assert not document.inline_shapes
    position = {
        axis: int(anchor.find(f"{qn(f'wp:{axis}')}/{qn('wp:posOffset')}").text) / 12700
        for axis in ("positionH", "positionV")
    }
    assert position == {"positionH": pytest.approx(LEFT), "positionV": pytest.approx(110)}
    assert anchor.find(f"{qn('wp:positionH')}").get("relativeFrom") == "page"
    assert anchor.find(qn("wp:wrapSquare")) is not None
    assert int(anchor.get("distR")) / 12700 == pytest.approx(12, abs=0.5)

    paragraphs = document.paragraphs
    assert all(p.text.strip() for p in paragraphs)  # no paragraph holds only the picture
    assert paragraphs[0].paragraph_format.left_indent.pt == pytest.approx(182, abs=0.5)


def test_floating_picture_is_anchored_on_the_first_line_beside_it(tmp_path):
    document = _convert(_picture_page(tmp_path, first_line_above=True), tmp_path)

    (paragraph,) = _paragraphs(document)
    runs = paragraph._p.xpath("./w:r")
    anchored = [i for i, run in enumerate(runs) if run.xpath(".//wp:anchor")]
    assert anchored and anchored[0] > 0
    before = "".join(text for run in runs[: anchored[0]] for text in run.xpath(".//w:t/text()"))
    assert before.strip() == _opening_line()


def test_two_column_page_reads_each_column_in_turn_side_by_side(tmp_path):
    gutter = 18
    width = (RIGHT - LEFT - gutter) / 2
    lines = wrap(" ".join([LOREM] * 4), width)
    left, right = lines[:12], lines[12:24]
    heading = "Two columns"
    (closing,) = wrap(LOREM, RIGHT - LEFT)[:1]

    def draw(page, _):
        x = (612 - text_width(heading, "hebo", 16)) / 2
        page.insert_text((x, 90), heading, fontname="hebo", fontsize=16)
        for i, line in enumerate(left):
            page.insert_text((LEFT, 120 + i * PITCH), line, fontsize=SIZE)
        for i, line in enumerate(right):
            page.insert_text((RIGHT - width, 125 + i * PITCH), line, fontsize=SIZE)
        page.insert_text((LEFT, 320), closing, fontsize=SIZE)

    document = _convert(build_pdf(tmp_path, draw), tmp_path)

    content = [
        child.tag
        for child in document.element.body
        if child.tag == qn("w:tbl") or "".join(child.itertext()).strip()
    ]
    assert content == [qn("w:p"), qn("w:tbl"), qn("w:p")]
    (table,) = document.tables
    assert table.style is None or table.style.name != "Table Grid"
    margins = table._tbl.tblPr.find(qn("w:tblCellMar"))
    assert [side.get(qn("w:w")) for side in margins] == ["0", "0"]
    cells = table.rows[0].cells
    assert [" ".join(p.text for p in cell.paragraphs) for cell in cells] == [
        " ".join(left),
        " ".join(right),
    ]
    assert cells[0].width.pt == pytest.approx(width + gutter / 2, abs=3.0)
    assert [p.text for p in _paragraphs(document)] == [heading, closing]


def test_table_without_borders_becomes_a_word_table_and_lists_stay_paragraphs(tmp_path):
    rows = [
        ("Region", "Q1", "Q2", "Total"),
        ("North", "1,204", "1,330", "2,534"),
        ("South", "980", "1,045", "2,025"),
        ("East", "2,310", "2,288", "4,598"),
    ]
    numbers_right = (300, 380, 460)

    def draw(page, _):
        for i, (name, *numbers) in enumerate(rows):
            y = 100 + i * PITCH
            page.insert_text((LEFT, y), name, fontsize=SIZE)
            for x1, number in zip(numbers_right, numbers, strict=True):
                page.insert_text((x1 - text_width(number), y), number, fontsize=SIZE)
        for i in range(3):
            y = 200 + i * PITCH
            page.insert_text((LEFT, y), "•", fontsize=SIZE)
            page.insert_text((LEFT + 14, y), f"Point {i}", fontsize=SIZE)
            page.insert_text((LEFT + 200, y), "London", fontsize=SIZE)
            page.insert_text((RIGHT - text_width("2024"), y), "2024", fontsize=SIZE)
        for i in range(3):
            y = 280 + i * PITCH
            page.insert_text((LEFT, y), f"Job title {i}", fontsize=SIZE)
            page.insert_text((RIGHT - text_width("2020 - 2024"), y), "2020 - 2024", fontsize=SIZE)

    document = _convert(build_pdf(tmp_path, draw), tmp_path)

    (table,) = document.tables
    assert [[cell.text for cell in row.cells] for row in table.rows] == [list(r) for r in rows]
    assert table.style is None or table.style.name != "Table Grid"
    margins = table._tbl.tblPr.find(qn("w:tblCellMar"))
    assert [side.get(qn("w:w")) for side in margins] == ["0", "0"]
    numbers = [table.cell(r, 1).paragraphs[0] for r in range(len(rows))]
    assert {p.alignment for p in numbers} == {WD_PARAGRAPH_ALIGNMENT.RIGHT}
    assert [p.text for p in _paragraphs(document)] == [
        *(f"Point {i}\tLondon\t2024" for i in range(3)),
        *(f"Job title {i}\t2020 - 2024" for i in range(3)),
    ]


def test_table_without_borders_inside_a_column_is_a_table_in_its_cell(tmp_path):
    gutter = 18
    width = (RIGHT - LEFT - gutter) / 2
    lines = wrap(" ".join([LOREM] * 6), width)
    rows = [("Item", "Qty", "Cost"), ("Bolt", "40", "3.20"), ("Nut", "80", "1.10")]

    def draw(page, _):
        for i, line in enumerate(lines[:6]):
            page.insert_text((LEFT, 100 + i * PITCH), line, fontsize=SIZE)
        for i, (item, *numbers) in enumerate(rows):
            y = 100 + 7 * PITCH + i * PITCH
            page.insert_text((LEFT, y), item, fontsize=SIZE)
            for x1, number in zip((LEFT + 120, LEFT + 200), numbers, strict=True):
                page.insert_text((x1 - text_width(number), y), number, fontsize=SIZE)
        for i, line in enumerate(lines[6:22]):
            page.insert_text((RIGHT - width, 105 + i * PITCH), line, fontsize=SIZE)

    document = _convert(build_pdf(tmp_path, draw), tmp_path)

    (layout,) = document.tables
    left, right = layout.rows[0].cells
    (table,) = left.tables
    assert [[cell.text for cell in row.cells] for row in table.rows] == [list(r) for r in rows]
    assert [child.tag for child in left._tc][-2:] == [qn("w:tbl"), qn("w:p")]
    assert left.paragraphs[-1].paragraph_format.line_spacing.pt == 1.0
    assert " ".join(p.text for p in left.paragraphs).strip() == " ".join(lines[:6])
    assert " ".join(p.text for p in right.paragraphs) == " ".join(lines[6:22])
    assert right.tables == []
