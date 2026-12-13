"""Build layout model objects directly, for testing one step at a time."""

from __future__ import annotations

from pdf2doc.layout.fonts import resolve_font
from pdf2doc.layout.model import Span

CHAR_WIDTH = 0.5
"""Approximate glyph width as a fraction of the font size."""


def span(
    text: str,
    x0: float,
    baseline: float,
    *,
    size: float = 10.0,
    x1: float | None = None,
    font: str = "Helvetica",
    bold: bool = False,
) -> Span:
    """A span of text starting at x0 on baseline. Its right edge is x1 if
    given, otherwise estimated from the text length."""
    flags = 16 if bold else 0
    return Span(
        text=text,
        x0=x0,
        y0=baseline - 0.8 * size,
        x1=x1 if x1 is not None else x0 + CHAR_WIDTH * size * len(text),
        y1=baseline + 0.2 * size,
        baseline=baseline,
        size=size,
        font=resolve_font(font, flags),
        color=None,
    )
