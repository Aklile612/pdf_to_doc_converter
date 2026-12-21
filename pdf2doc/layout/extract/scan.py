"""Tell scanned pages from pages with real text.

A page is a scan when images cover most of it and the only text drawn on them
is incidental: a page number, a Bates number or a download notice in the
margins, a diagonal watermark, or a few stray characters. Hidden text, such as
the layer of a searchable scan, says nothing about what is in the image, so it
does not count.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import pymupdf

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.extract.hocr import Box


@dataclass(frozen=True)
class Scan:
    """What makes a page a scan."""

    images: frozenset[Box]
    """The images that together are the scanned page."""
    stamps: tuple[Box, ...] = ()
    """Text drawn over the scan in its margins, which is kept as it is."""


def find_scan(page: pymupdf.Page, images: list[Box], config: LayoutConfig) -> Scan | None:
    """The scan that fills page, given the boxes of its images, or None when the
    page has real text or no page-sized image."""
    area = pymupdf.Rect(0, 0, page.cropbox.width, page.cropbox.height)
    scanned = scan_images(images, area, config)
    if not scanned:
        return None
    stamps = []
    stray_chars = 0
    for trace in page.get_texttrace():
        chars = sum(not chr(char[0]).isspace() for char in trace["chars"])
        if not chars or is_hidden(trace):
            continue
        if min(abs(part) for part in trace["dir"]) > config.scan_watermark_slope:
            continue
        if _in_margin(trace["bbox"], area, config):
            stamps.append(tuple(trace["bbox"]))
        else:
            stray_chars += chars
    if stray_chars > config.ocr_text_char_threshold:
        return None
    return Scan(scanned, tuple(stamps))


def scan_images(images: list[Box], area: pymupdf.Rect, config: LayoutConfig) -> frozenset[Box]:
    """The images that show a scanned page: each one covering enough of the page
    by itself, or else the strips or tiles that do so side by side."""
    needed = config.ocr_image_coverage * area.get_area()
    single = [box for box in images if _size(box) >= needed]
    if single or sum(map(_size, images)) < config.scan_tile_fill * needed:
        return frozenset(single)
    for tiles in _touching(images, config.scan_tile_gap):
        whole = _size(box_around(tiles))
        if whole >= needed and sum(map(_size, tiles)) >= config.scan_tile_fill * whole:
            return frozenset(tiles)
    return frozenset()


def is_hidden(trace: dict) -> bool:
    """Whether a text trace leaves no mark on the page."""
    return trace["type"] == 3 or trace["opacity"] == 0


def box_around(boxes: Iterable[Box]) -> Box:
    """The smallest box around boxes."""
    x0, y0, x1, y1 = zip(*boxes, strict=True)
    return min(x0), min(y0), max(x1), max(y1)


def _touching(boxes: list[Box], gap: float) -> list[list[Box]]:
    """Group boxes that lie within gap of each other, directly or through others."""
    finished: list[list[Box]] = []
    growing: list[tuple[float, list[Box]]] = []
    for box in sorted(boxes, key=lambda item: item[1]):
        bottom, joined, rest = box[3], [box], []
        for low, group in growing:
            if low + gap < box[1]:
                # Boxes come from top to bottom, so nothing later can reach it.
                finished.append(group)
            elif any(_near(box, other, gap) for other in reversed(group)):
                bottom, joined = max(bottom, low), group + joined
            else:
                rest.append((low, group))
        growing = [*rest, (bottom, joined)]
    return finished + [group for _, group in growing]


def _near(a: Box, b: Box, gap: float) -> bool:
    return a[0] <= b[2] + gap and b[0] <= a[2] + gap and a[1] <= b[3] + gap and b[1] <= a[3] + gap


def _in_margin(box: Box, area: pymupdf.Rect, config: LayoutConfig) -> bool:
    """Whether box lies entirely in the outer band along one side of the page."""
    x, y = config.scan_stamp_margin * area.width, config.scan_stamp_margin * area.height
    return box[2] <= x or box[3] <= y or box[0] >= area.width - x or box[1] >= area.height - y


def _size(box: Box) -> float:
    return (box[2] - box[0]) * (box[3] - box[1])
