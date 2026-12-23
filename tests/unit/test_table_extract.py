from __future__ import annotations

import pymupdf

from pdf2doc.layout.config import DEFAULT_CONFIG
from pdf2doc.layout.extract import extract_page
from pdf2doc.layout.model import Border

XS, YS = (72, 172, 272, 372), (100, 130, 160, 190)
BLUE = (0, 0, 0.6)


def _table(draw, cells=True):
    """The one table extract_page finds on a page drawn by draw, with a word in
    each cell of the 3x3 grid XS by YS if cells."""
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    draw(page)
    if cells:
        for r in range(3):
            for c in range(3):
                page.insert_text((XS[c] + 5, YS[r] + 18), f"r{r}c{c}", fontsize=10)
    (table,) = extract_page(page, DEFAULT_CONFIG).tables
    return table


def _grid(page, width=0.5, xs=XS, ys=YS):
    for x in xs:
        page.draw_line((x, ys[0]), (x, ys[-1]), width=width)
    for y in ys:
        page.draw_line((xs[0], y), (xs[-1], y), width=width)


def _header_fill(page):
    """Shade the header row across the table. A fill draws no line, but its
    edges let PyMuPDF 1.x find cells whose outer side has none."""
    page.draw_rect(pymupdf.Rect(XS[0], YS[0], XS[-1], YS[1]), color=None, fill=(0.85,) * 3)


def _cell(table, row, col):
    return next(cell for cell in table.cells if (cell.row, cell.col) == (row, col))


def _text(cell):
    return " ".join(span.text for span in cell.spans)


def test_each_side_takes_the_width_and_color_of_its_line():
    def draw(page):
        _grid(page)
        page.draw_line((XS[0], YS[0]), (XS[-1], YS[0]), width=2, color=BLUE)

    table = _table(draw)

    top = _cell(table, 0, 1)
    assert top.top == Border(2.0, "000099")
    assert top.bottom == top.left == top.right == Border(0.5, None)


def test_side_without_a_line_has_no_border():
    def draw(page):
        _header_fill(page)
        for y in YS:
            page.draw_line((XS[0], y), (XS[-1], y), width=0.5)
        for x in XS[1:-1]:
            page.draw_line((x, YS[0]), (x, YS[-1]), width=0.5)

    table = _table(draw)

    assert [_cell(table, r, 0).left for r in range(3)] == [None] * 3
    assert [_cell(table, r, 2).right for r in range(3)] == [None] * 3
    assert _cell(table, 1, 1).left == Border(0.5, None)


def test_side_with_a_line_along_less_than_half_of_it_has_no_border():
    def draw(page):
        _header_fill(page)
        for y in YS:
            page.draw_line((XS[0], y), (XS[-1], y), width=0.5)
        for x in XS[1:]:
            page.draw_line((x, YS[0]), (x, YS[-1]), width=0.5)
        page.draw_line((XS[0], YS[0]), (XS[0], YS[0] + 10), width=0.5)
        page.draw_line((XS[0], YS[1]), (XS[0], YS[1] + 20), width=0.5)

    table = _table(draw)

    assert _cell(table, 0, 0).left is None
    assert _cell(table, 1, 0).left == Border(0.5, None)


def test_lines_drawn_as_thin_filled_rectangles_are_borders():
    def draw(page):
        for x in XS:
            page.draw_rect(pymupdf.Rect(x - 0.5, YS[0], x + 0.5, YS[-1]), color=None, fill=BLUE)
        for y in YS:
            page.draw_rect(pymupdf.Rect(XS[0], y - 0.5, XS[-1], y + 0.5), color=None, fill=BLUE)

    cell = _cell(_table(draw), 1, 1)

    assert cell.top == cell.left == cell.bottom == cell.right == Border(1.0, "000099")


def test_table_whose_lines_cannot_be_read_gets_thin_lines_all_round():
    def draw(page):
        shape = page.new_shape()
        for x in XS:
            shape.draw_quad(pymupdf.Rect(x - 0.3, YS[0], x + 0.3, YS[-1]).quad)
        for y in YS:
            shape.draw_quad(pymupdf.Rect(XS[0], y - 0.3, XS[-1], y + 0.3).quad)
        shape.finish(fill=(0, 0, 0), color=None)
        shape.commit()

    table = _table(draw)

    assert {(c.top, c.left, c.bottom, c.right) for c in table.cells} == {(Border(0.5, None),) * 4}


def test_fill_over_a_cell_shades_it():
    def draw(page):
        page.draw_rect(pymupdf.Rect(XS[0], YS[0], XS[-1], YS[1]), color=None, fill=(0.85,) * 3)
        page.draw_rect(pymupdf.Rect(XS[2], YS[2], XS[3], YS[3]), color=None, fill=(1, 1, 0.6))
        _grid(page)

    table = _table(draw)

    assert [_cell(table, 0, c).shading for c in range(3)] == ["D9D9D9"] * 3
    assert _cell(table, 2, 2).shading == "FFFF99"
    assert _cell(table, 1, 1).shading is None


def test_fill_over_less_than_half_of_a_cell_does_not_shade_it():
    def draw(page):
        page.draw_rect(pymupdf.Rect(XS[0] + 5, YS[0] + 5, XS[0] + 40, YS[1] - 5), fill=(1, 0, 0))
        _grid(page)

    assert _cell(_table(draw), 0, 0).shading is None


def test_last_fill_painted_over_a_cell_is_its_shading_and_white_is_none():
    def draw(page):
        page.draw_rect(pymupdf.Rect(XS[0], YS[0], XS[-1], YS[-1]), color=None, fill=(0.85,) * 3)
        page.draw_rect(pymupdf.Rect(XS[0], YS[0], XS[1], YS[1]), color=None, fill=(1, 1, 1))
        page.draw_rect(pymupdf.Rect(XS[1], YS[0], XS[2], YS[1]), color=None, fill=(0, 0, 0))
        _grid(page)

    table = _table(draw)

    assert [_cell(table, 0, c).shading for c in range(3)] == [None, "000000", "D9D9D9"]


def test_fill_larger_than_the_table_does_not_shade_it():
    def draw(page):
        page.draw_rect(page.rect, color=None, fill=(1, 0.95, 0.8))
        _grid(page)

    assert {cell.shading for cell in _table(draw).cells} == {None}


INNER_XS, INNER_YS = (XS[1] + 8, XS[1] + 50, XS[1] + 92), (YS[1] + 4, YS[1] + 14, YS[1] + 26)


def _inner(page, xs=INNER_XS, ys=INNER_YS):
    _grid(page, xs=xs, ys=ys)
    for i, word in enumerate(["k1", "v1", "k2", "v2"]):
        page.insert_text((xs[i % 2] + 3, ys[i // 2] + 9), word, fontsize=7)


def _nested(cell):
    (inner,) = cell.tables
    return [[_text(_cell(inner, r, c)) for c in range(2)] for r in range(2)]


def test_table_drawn_inside_a_cell_is_in_that_cell():
    def draw(page):
        _grid(page)
        _inner(page)

    table = _table(draw, cells=False)

    middle = _cell(table, 1, 1)
    assert _nested(middle) == [["k1", "v1"], ["k2", "v2"]]
    assert middle.spans == []
    assert [len(cell.tables) for cell in table.cells].count(1) == 1


def test_table_drawn_inside_a_cell_up_to_its_sides_is_in_that_cell():
    def draw(page):
        _grid(page)
        _inner(page, xs=(XS[1] + 8, XS[1] + 50, XS[2]), ys=(YS[1] + 8, YS[1] + 19, YS[2]))

    table = _table(draw, cells=False)

    assert len(table.col_edges) == len(table.row_edges) == 4
    assert _nested(_cell(table, 1, 1)) == [["k1", "v1"], ["k2", "v2"]]


def test_vertical_text_inside_a_table_in_a_cell_goes_to_the_inner_cell():
    def draw(page):
        _grid(page)
        _grid(page, xs=(XS[1] + 8, XS[1] + 50, XS[1] + 92), ys=(YS[1] + 6, YS[1] + 24))
        page.insert_text((XS[1] + 20, YS[1] + 22), "Up", fontsize=7, rotate=90)
        page.insert_text((XS[1] + 53, YS[1] + 17), "Text", fontsize=7)

    table = _table(draw, cells=False)

    (inner,) = _cell(table, 1, 1).tables
    assert _cell(inner, 0, 0).rotation == 90
    assert _text(_cell(inner, 0, 0)) == "Up"
    assert _cell(table, 1, 1).rotation == 0


def test_text_in_a_slot_of_the_grid_with_open_sides_is_kept_in_a_cell():
    def draw(page):
        for y in YS[:3]:
            page.draw_line((XS[0], y), (XS[-1], y), width=0.5)
        page.draw_line((XS[0], YS[3]), (XS[2], YS[3]), width=0.5)
        for x in XS[:3]:
            page.draw_line((x, YS[0]), (x, YS[-1]), width=0.5)
        page.draw_line((XS[3], YS[0]), (XS[3], YS[2]), width=0.5)

    corner = _cell(_table(draw), 2, 2)

    assert _text(corner) == "r2c2"
    assert corner.right is None and corner.bottom is None
    assert corner.left == corner.top == Border(0.5, None)
