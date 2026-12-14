"""Build Tesseract hOCR documents in code, to test OCR without the engine.

Boxes are (x0, y0, x1, y1) in pixels of the rendered page; a Letter page
rendered at 300 dpi is 2550 x 3300 pixels.
"""

from __future__ import annotations

from xml.sax.saxutils import escape

Box = tuple[int, int, int, int]


def word(text: str, box: Box, confidence: int = 95) -> str:
    return (
        f"<span class='ocrx_word' title='bbox {_bbox(box)}; x_wconf {confidence}'>"
        f"{escape(text)}</span>"
    )


def line(box: Box, *words: str, height: int = 40, offset: int = -8) -> str:
    """A text line whose baseline sits offset pixels from its bottom edge."""
    title = f"bbox {_bbox(box)}; baseline 0 {offset}; x_size {height}"
    return f"<span class='ocr_line' title=\"{title}\">{''.join(words)}</span>"


def photo(box: Box) -> str:
    return f"<div class='ocr_photo' title=\"bbox {_bbox(box)}\"></div>"


def page(*parts: str) -> bytes:
    body = "".join(parts)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<html xmlns="http://www.w3.org/1999/xhtml"><body>'
        f"<div class='ocr_page' title='bbox 0 0 2550 3300'>{body}</div>"
        "</body></html>"
    ).encode()


def _bbox(box: Box) -> str:
    return " ".join(str(value) for value in box)
