"""Parse Tesseract's hOCR output into text lines and picture regions.

hOCR is XHTML in which each element's class says what it is (ocr_line,
ocrx_word, ocr_photo, ...) and its title holds properties such as
"bbox 30 32 453 50; baseline -0.005 -4; x_size 22". All values are in pixels
of the image Tesseract read.
"""

from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, field

Box = tuple[float, float, float, float]

_LINE_CLASSES = frozenset({"ocr_line", "ocr_header", "ocr_caption", "ocr_textfloat"})


@dataclass(frozen=True)
class OcrWord:
    text: str
    box: Box
    confidence: float
    """Tesseract's confidence in the word, 0-100."""


@dataclass
class OcrLine:
    box: Box
    baseline: float
    """y of the baseline at the line's left edge."""
    height: float
    """Ascender-to-descender height of the line's font (Tesseract's x_size)."""
    words: list[OcrWord] = field(default_factory=list)


@dataclass(frozen=True)
class HocrPage:
    lines: list[OcrLine]
    photos: list[Box]
    """Regions Tesseract judged to be pictures rather than text."""


def parse_hocr(data: bytes | str) -> HocrPage:
    lines: list[OcrLine] = []
    photos: list[Box] = []
    for element in ElementTree.fromstring(data).iter():
        kind = element.get("class")
        if kind == "ocr_photo":
            photos.append(_box(_properties(element)))
        elif kind in _LINE_CLASSES:
            lines.append(_line(element))
    return HocrPage(lines=lines, photos=photos)


def _line(element: ElementTree.Element) -> OcrLine:
    props = _properties(element)
    box = _box(props)
    offset = float(props["baseline"][1]) if "baseline" in props else 0.0
    height = float(props["x_size"][0]) if "x_size" in props else box[3] - box[1]
    words = []
    for word in element.iter():
        if word.get("class") != "ocrx_word":
            continue
        text = "".join(word.itertext()).strip()
        if text:
            word_props = _properties(word)
            confidence = float(word_props.get("x_wconf", ["0"])[0])
            words.append(OcrWord(text=text, box=_box(word_props), confidence=confidence))
    return OcrLine(box=box, baseline=box[3] + offset, height=height, words=words)


def _properties(element: ElementTree.Element) -> dict[str, list[str]]:
    props = {}
    for part in element.get("title", "").split(";"):
        tokens = part.split()
        if len(tokens) > 1:
            props[tokens[0]] = tokens[1:]
    return props


def _box(props: dict[str, list[str]]) -> Box:
    x0, y0, x1, y1 = (float(value) for value in props["bbox"])
    return x0, y0, x1, y1
