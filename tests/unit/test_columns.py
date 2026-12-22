from __future__ import annotations

from pdf2doc.layout.analyze.columns import split_columns
from pdf2doc.layout.analyze.rows import build_rows
from pdf2doc.layout.config import DEFAULT_CONFIG
from pdf2doc.layout.model import Picture
from tests.factories import span

LEFT, RIGHT = 72.0, 540.0
GUTTER = 297.0, 315.0


def _column(name, x, first, count, pitch=12.0):
    return [span(f"{name} {i}", x, first + i * pitch, x1=x + 220) for i in range(count)]


def _full(text, baseline):
    return span(text, LEFT, baseline, x1=RIGHT)


def _split(*spans, pictures=(), obstacles=()):
    rows = build_rows(list(spans), DEFAULT_CONFIG)
    return split_columns(rows, list(pictures), [], list(obstacles), LEFT, RIGHT, DEFAULT_CONFIG)


def _texts(column):
    return [row.text for row in column.rows]


def test_columns_with_offset_lines_are_read_one_after_the_other():
    split = _split(
        _full("Heading", 90),
        *_column("left", LEFT, 120, 6),
        *_column("right", GUTTER[1], 125, 6),
        _full("Footer", 210),
    )

    (region,) = split.regions
    assert [_texts(column) for column in region] == [
        [f"left {i}" for i in range(6)],
        [f"right {i}" for i in range(6)],
    ]
    assert [(column.x0, column.x1) for column in region] == [(LEFT, 292.0), (315.0, 535.0)]
    assert [row.text for row in split.rows] == ["Heading", "Footer"]


def test_lines_shared_by_both_columns_are_split_between_them():
    (region,) = _split(*_column("left", LEFT, 120, 5), *_column("right", GUTTER[1], 120, 5)).regions

    assert [_texts(column) for column in region] == [
        [f"left {i}" for i in range(5)],
        [f"right {i}" for i in range(5)],
    ]


def test_lines_that_continue_the_text_above_stay_out_of_the_columns():
    split = _split(
        _full("End of the list above", 100),
        span("its last item", LEFT, 112, x1=200),
        *_column("left", LEFT, 134, 5),
        *_column("right", GUTTER[1], 126, 6),
    )

    (region,) = split.regions
    assert _texts(region[0])[0] == "left 0"
    assert [row.text for row in split.rows] == ["End of the list above", "its last item"]


def test_heading_that_leads_into_the_text_below_stays_out_of_the_columns():
    split = _split(
        *_column("left", LEFT, 120, 6),
        *_column("right", GUTTER[1], 120, 6),
        span("Next section", LEFT, 200, x1=160),
        _full("Text of the next section", 212),
    )

    (region,) = split.regions
    assert _texts(region[0])[-1] == "left 5"
    assert [row.text for row in split.rows] == ["Next section", "Text of the next section"]


def test_longer_column_keeps_its_last_paragraph_when_nothing_follows():
    split = _split(
        *_column("left", LEFT, 120, 6),
        *_column("more", LEFT, 200, 3),
        *_column("right", GUTTER[1], 120, 4),
    )

    (region,) = split.regions
    assert _texts(region[0]) == [*(f"left {i}" for i in range(6)), "more 0", "more 1", "more 2"]
    assert split.rows == []


def test_longer_column_keeps_its_last_paragraph_above_text_further_down():
    split = _split(
        *_column("left", LEFT, 120, 6),
        *_column("more", LEFT, 200, 3),
        *_column("right", GUTTER[1], 120, 4),
        _full("Footer", 300),
    )

    (region,) = split.regions
    assert _texts(region[0])[-1] == "more 2"
    assert [row.text for row in split.rows] == ["Footer"]


def test_narrow_text_beside_lines_is_not_a_column():
    rows = [span(f"Job title {i}", LEFT, 120 + i * 14, x1=250) for i in range(5)] + [
        span("2020 - 2024", 470, 120 + i * 14, x1=RIGHT) for i in range(5)
    ]

    split = _split(*rows)

    assert split.regions == []
    assert len(split.rows) == 5


def test_two_lines_side_by_side_are_not_columns():
    split = _split(*_column("left", LEFT, 120, 2), *_column("right", GUTTER[1], 120, 2))

    assert split.regions == []


def _table(x, first, count, pitch=14.0):
    """Lines of three pieces each, the rows of a table 228 points wide."""
    spans = []
    for i in range(count):
        y = first + i * pitch
        spans += [span(f"Row {i}", x, y), span(f"{i},204", x + 150, y), span(f"{i}80", x + 200, y)]
    return spans


def test_wide_table_whose_columns_pair_into_two_halves_is_not_columns():
    left = _table(LEFT, 120, 5)
    right = [span(f"{i},330", GUTTER[1] + 150 * k, 120 + i * 14) for i in range(5) for k in (0, 1)]

    split = _split(*left, *right)

    assert split.regions == []
    assert len(split.rows) == 5


def test_table_beside_short_pieces_such_as_dates_is_not_columns():
    rows = []
    for i in range(4):
        y = 120 + i * 14
        rows += [span(f"Row {i}", LEFT, y), span(f"{i},204", LEFT + 150, y)]
        rows += [span(f"{i},330", GUTTER[1], y), span(f"{i},450", GUTTER[1] + 150, y)]
    for i in range(4):
        y = 190 + i * 14
        rows += [span(f"Point {i}", LEFT, y), span("London", LEFT + 150, y)]
        rows += [span("2020 - 2024", RIGHT - 55, y, x1=RIGHT)]

    split = _split(*rows)

    assert split.regions == []
    assert len(split.rows) == 8


def test_table_beside_a_column_of_running_text_is_in_its_own_column():
    split = _split(*_table(LEFT, 120, 4), *_column("right", GUTTER[1], 120, 8))

    (region,) = split.regions
    left, right = region
    assert [len(row.segments) for row in left.rows] == [3, 3, 3, 3]
    assert _texts(right) == [f"right {i}" for i in range(8)]


def test_picture_inside_a_column_belongs_to_it():
    picture = Picture(LEFT, 170, 280, 230, data=b"")

    (region,) = _split(
        *_column("left", LEFT, 120, 4),
        *_column("below", LEFT, 250, 3),
        *_column("right", GUTTER[1], 120, 10),
        pictures=[picture],
    ).regions

    assert region[0].pictures == [picture]
    assert region[1].pictures == []


def test_table_between_columns_splits_them_into_two_regions():
    split = _split(
        *_column("upper left", LEFT, 120, 4),
        *_column("upper right", GUTTER[1], 120, 4),
        *_column("lower left", LEFT, 260, 4),
        *_column("lower right", GUTTER[1], 260, 4),
        obstacles=[(170.0, 240.0)],
    )

    assert [_texts(region[0])[0] for region in split.regions] == ["upper left 0", "lower left 0"]
