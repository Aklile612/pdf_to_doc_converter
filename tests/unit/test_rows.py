from __future__ import annotations

from pdf2doc.layout.analyze.rows import build_rows
from pdf2doc.layout.config import DEFAULT_CONFIG, LayoutConfig
from tests.factories import span


def test_spans_on_one_baseline_form_one_row_in_reading_order():
    rows = build_rows(
        [span("world", 110, 100.5), span("Hello", 72, 100), span("Next", 72, 114)], DEFAULT_CONFIG
    )

    assert [row.text for row in rows] == ["Helloworld", "Next"]
    assert rows[0].baseline == 100


def test_wide_gap_splits_a_row_into_segments():
    rows = build_rows([span("Engineer", 72, 100), span("2020", 500, 100)], DEFAULT_CONFIG)

    assert [segment.text for segment in rows[0].segments] == ["Engineer", "2020"]


def test_segment_gap_is_configurable():
    spans = [span("Engineer", 72, 100), span("2020", 500, 100)]

    rows = build_rows(spans, LayoutConfig(segment_gap=100.0))

    assert len(rows[0].segments) == 1


def test_leading_bullet_is_split_from_the_text():
    rows = build_rows([span("• Item text", 72, 100)], DEFAULT_CONFIG)

    assert rows[0].bullet is not None
    assert rows[0].bullet.text == "•"
    assert rows[0].text == "Item text"


def test_separate_bullet_span_becomes_the_row_bullet():
    rows = build_rows([span("•", 72, 100), span("Item", 84, 100)], DEFAULT_CONFIG)

    assert rows[0].bullet.text == "•"
    assert rows[0].text == "Item"


def test_dash_attached_to_a_word_is_not_a_bullet():
    rows = build_rows([span("-5 degrees", 72, 100)], DEFAULT_CONFIG)

    assert rows[0].bullet is None
    assert rows[0].text == "-5 degrees"


def test_text_drawn_twice_in_place_is_kept_once():
    rows = build_rows([span("Bold", 72, 100), span("Bold", 72.3, 100)], DEFAULT_CONFIG)

    assert rows[0].text == "Bold"


def test_row_size_is_the_size_covering_most_text():
    rows = build_rows(
        [span("A", 72, 100, size=14), span("longer body text", 90, 100)], DEFAULT_CONFIG
    )

    assert rows[0].size == 10.0
