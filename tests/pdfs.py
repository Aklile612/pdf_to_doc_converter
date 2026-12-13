"""Build small PDFs in code, so tests need no binary fixtures."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pymupdf

LEFT, RIGHT, SIZE, PITCH = 72.0, 540.0, 11.0, 14.0
"""Text area, body font size, and line pitch of a Letter page with 1-inch margins."""

LOREM = (
    "Layout reconstruction keeps the structure of the source document intact so that "
    "the converted file reads naturally, wraps where it should, and remains easy to edit "
    "after conversion without fighting stray breaks, tables, or columns."
)


def text_width(text: str, font: str = "helv", size: float = SIZE) -> float:
    return pymupdf.get_text_length(text, fontname=font, fontsize=size)


def wrap(text: str, width: float, font: str = "helv", size: float = SIZE) -> list[str]:
    """Greedy word wrap of text into lines no wider than width."""
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and text_width(candidate, font, size) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    return [*lines, current]


def build_pdf(
    directory: Path,
    draw: Callable[[pymupdf.Page, int], None],
    pages: int = 1,
    name: str = "input.pdf",
) -> str:
    """Create a PDF of Letter-size pages, calling draw(page, index) on each."""
    path = Path(directory) / name
    doc = pymupdf.open()
    for index in range(pages):
        draw(doc.new_page(width=612, height=792), index)
    doc.save(path)
    doc.close()
    return str(path)
