from __future__ import annotations

import pytest

from pdf2doc.layout.analyze.paragraphs import build_paragraphs
from pdf2doc.layout.analyze.rows import build_rows
from pdf2doc.layout.config import DEFAULT_CONFIG, LayoutConfig
from tests.factories import span

LEFT, RIGHT = 72.0, 540.0


def _paragraphs(spans, config=DEFAULT_CONFIG):
    return build_paragraphs(build_rows(spans, config), LEFT, RIGHT, config)


def test_lines_that_wrap_at_the_margin_merge_into_one_paragraph():
    paragraphs = _paragraphs(
        [
            span("first line of a paragraph", LEFT, 100, x1=538),
            span("second line", LEFT, 113),
        ]
    )

    assert len(paragraphs) == 1
    assert paragraphs[0].line_pitch == 13


def test_unevenly_spaced_lines_keep_the_paragraph_height():
    baselines = [100, 112.6, 125.6, 138.0, 151.6]
    rows = [span("wrapped line of a scanned page", LEFT, y, x1=538) for y in baselines[:-1]]
    paragraphs = _paragraphs([*rows, span("last line", LEFT, baselines[-1])])

    assert len(paragraphs) == 1
    assert paragraphs[0].line_pitch == pytest.approx((151.6 - 100) / 4)


def test_line_ending_well_short_of_the_margin_ends_the_paragraph():
    paragraphs = _paragraphs([span("Short line.", LEFT, 100), span("New paragraph", LEFT, 113)])

    assert len(paragraphs) == 2


def test_large_line_gap_starts_a_new_paragraph_unless_configured_otherwise():
    spans = [span("first line", LEFT, 100, x1=538), span("second line", LEFT, 120)]

    assert len(_paragraphs(spans)) == 2
    assert len(_paragraphs(spans, LayoutConfig(max_line_pitch=2.5))) == 1


def test_text_ending_at_the_margin_gets_a_right_tab_stop():
    paragraphs = _paragraphs([span("Engineer", LEFT, 100), span("2020", 520, 100, x1=RIGHT)])

    (tab,) = paragraphs[0].tab_stops
    assert (tab.position, tab.align) == (RIGHT - LEFT, "right")


def test_single_centered_line_is_center_aligned():
    width = 100.0
    x0 = (LEFT + RIGHT - width) / 2

    paragraphs = _paragraphs([span("Title", x0, 100, x1=x0 + width)])

    assert paragraphs[0].alignment == "center"


def test_lines_all_ending_at_the_margin_are_justified():
    paragraphs = _paragraphs(
        [
            span("one", LEFT, 100, x1=RIGHT),
            span("two", LEFT, 113, x1=RIGHT),
            span("three", LEFT, 126, x1=RIGHT),
            span("end", LEFT, 139),
        ]
    )

    assert len(paragraphs) == 1
    assert paragraphs[0].alignment == "justify"


def test_bullet_paragraph_has_hanging_indent():
    paragraphs = _paragraphs([span("•", 82, 100), span("Item", 94, 100)])

    assert paragraphs[0].is_bullet
    assert paragraphs[0].left_indent == pytest.approx(22)
    assert paragraphs[0].first_line_indent == pytest.approx(-12)
