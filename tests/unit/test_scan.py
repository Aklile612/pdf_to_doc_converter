"""Telling scanned pages from pages with real text, by the images and the text
drawn on them."""

from __future__ import annotations

import pymupdf
import pytest

from pdf2doc.layout.config import DEFAULT_CONFIG
from pdf2doc.layout.extract.scan import find_scan, scan_images

LETTER = pymupdf.Rect(0, 0, 612, 792)
WHOLE = (0.0, 0.0, 612.0, 792.0)


def page_with(*texts: tuple[tuple[float, float], str, dict]) -> pymupdf.Page:
    """A Letter page with text at the given points; the dicts are insert_text options."""
    page = pymupdf.open().new_page(width=612, height=792)
    for point, text, options in texts:
        page.insert_text(point, text, **options)
    return page


def tilted(point: tuple[float, float], degrees: float) -> dict:
    return {"morph": (pymupdf.Point(point), pymupdf.Matrix(degrees)), "fontsize": 40}


def test_a_page_sized_image_without_text_is_a_scan():
    scan = find_scan(page_with(), [WHOLE], DEFAULT_CONFIG)

    assert scan.images == {WHOLE}
    assert scan.stamps == ()


@pytest.mark.parametrize("images", [[], [(100, 100, 300, 300)]], ids=["no-image", "small-figure"])
def test_a_page_without_a_page_sized_image_is_not_a_scan(images):
    assert find_scan(page_with(), images, DEFAULT_CONFIG) is None


def test_text_in_the_body_makes_an_image_a_background():
    page = page_with(((80, 300), "Quarterly results overview", {}))

    assert find_scan(page, [WHOLE], DEFAULT_CONFIG) is None


@pytest.mark.parametrize(
    ("point", "text", "options"),
    [
        ((270, 770), "Page 3 of 12", {}),
        ((450, 30), "ACME-000001234", {}),
        ((30, 560), "arXiv:hep-th/9901001v1 1 Jan 1999", {"rotate": 90}),
    ],
    ids=["footer", "header", "side"],
)
def test_text_in_the_margins_is_a_stamp_on_a_scan(point, text, options):
    scan = find_scan(page_with((point, text, options)), [WHOLE], DEFAULT_CONFIG)

    assert len(scan.stamps) == 1


@pytest.mark.parametrize(
    ("text", "options"),
    [
        ("CONFIDENTIAL", tilted((160, 560), 45)),
        ("A layer of hidden words that OCR wrote", {"render_mode": 3}),
        ("7", {}),
    ],
    ids=["watermark", "hidden", "stray"],
)
def test_text_that_is_not_content_leaves_a_page_a_scan(text, options):
    scan = find_scan(page_with(((160, 560), text, options)), [WHOLE], DEFAULT_CONFIG)

    assert scan is not None
    assert scan.stamps == ()


def test_slightly_tilted_text_is_content_not_a_watermark():
    page = page_with(((160, 560), "Real body text", tilted((160, 560), 2)))

    assert find_scan(page, [WHOLE], DEFAULT_CONFIG) is None


def test_touching_strips_are_one_scan_in_any_order():
    strips = [(0.0, y, 612.0, y + 99.0) for y in range(0, 792, 99)]

    assert scan_images(strips[::-1], LETTER, DEFAULT_CONFIG) == set(strips)


def test_touching_tiles_are_one_scan_and_a_separate_logo_is_not_part_of_it():
    tiles = [(x, y, x + 280.0, y + 350.0) for x in (0.0, 280.0) for y in (0.0, 350.0)]
    logo = (570.0, 740.0, 600.0, 780.0)

    assert scan_images([*tiles, logo], LETTER, DEFAULT_CONFIG) == set(tiles)


def test_photos_with_gaps_between_them_are_not_a_scan():
    photos = [(x, y, x + 280.0, y + 366.0) for x in (20.0, 312.0) for y in (20.0, 406.0)]

    assert scan_images(photos, LETTER, DEFAULT_CONFIG) == set()


def test_a_figure_on_a_page_sized_image_is_not_part_of_the_scan():
    assert scan_images([WHOLE, (100, 100, 200, 200)], LETTER, DEFAULT_CONFIG) == {WHOLE}
