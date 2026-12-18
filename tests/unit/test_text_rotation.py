"""Snapping a line's writing direction to a quarter turn."""

from __future__ import annotations

from pdf2doc.layout.extract.text import _rotation


def test_horizontal_text_is_upright():
    assert _rotation((1.0, 0.0)) == 0


def test_text_reading_bottom_to_top_is_90():
    assert _rotation((0.0, -1.0)) == 90


def test_text_reading_top_to_bottom_is_270():
    assert _rotation((0.0, 1.0)) == 270


def test_upside_down_text_is_180():
    assert _rotation((-1.0, 0.0)) == 180


def test_odd_angle_snaps_to_the_nearest_quarter_turn():
    assert _rotation((0.2, 0.98)) == 270
    assert _rotation((0.2, -0.98)) == 90
