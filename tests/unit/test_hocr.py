"""Parsing Tesseract's hOCR into lines, words, and picture regions."""

from __future__ import annotations

from pdf2doc.layout.extract.hocr import parse_hocr
from tests import hocr


def test_lines_carry_baseline_height_and_words():
    data = hocr.page(
        hocr.line(
            (30, 32, 453, 50),
            hocr.word("Linzensoep", (30, 32, 250, 50), 91),
            hocr.word("a", (260, 38, 270, 50), 53),
            height=23,
            offset=-4,
        )
    )

    (line,) = parse_hocr(data).lines

    assert line.box == (30, 32, 453, 50)
    assert line.baseline == 46
    assert line.height == 23
    assert [(w.text, w.confidence) for w in line.words] == [("Linzensoep", 91), ("a", 53)]
    assert line.words[0].box == (30, 32, 250, 50)


def test_headers_captions_and_floating_text_are_lines():
    parts = [
        f"<span class='{kind}' title='bbox 0 0 10 10'>{hocr.word('x', (0, 0, 10, 10))}</span>"
        for kind in ("ocr_header", "ocr_caption", "ocr_textfloat")
    ]

    assert len(parse_hocr(hocr.page(*parts)).lines) == 3


def test_missing_baseline_and_size_fall_back_to_the_box():
    data = hocr.page(
        f"<span class='ocr_line' title='bbox 0 10 100 40'>{hocr.word('x', (0, 10, 9, 40))}</span>"
    )

    (line,) = parse_hocr(data).lines

    assert line.baseline == 40
    assert line.height == 30


def test_empty_words_are_skipped_and_photos_are_found():
    data = hocr.page(
        hocr.photo((85, 51, 801, 410)),
        hocr.line((0, 0, 50, 20), hocr.word(" ", (0, 0, 5, 20)), hocr.word("ok", (10, 0, 30, 20))),
    )

    result = parse_hocr(data)

    assert [w.text for w in result.lines[0].words] == ["ok"]
    assert result.photos == [(85, 51, 801, 410)]


def test_special_characters_are_unescaped():
    data = hocr.page(hocr.line((0, 0, 50, 20), hocr.word("R&D <x>", (0, 0, 50, 20))))

    assert parse_hocr(data).lines[0].words[0].text == "R&D <x>"
