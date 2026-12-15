"""Recover isolated illustrations from a searchable scan without running OCR."""

from __future__ import annotations

import math
from collections.abc import Iterator

import pymupdf

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.model import Picture

Cell = tuple[int, int]


def scan_pictures(
    page: pymupdf.Page,
    raster: pymupdf.Rect,
    blocked: list[pymupdf.Rect],
    config: LayoutConfig,
) -> list[Picture]:
    """Crop high-contrast, self-contained areas away from known OCR words.

    A flattened raster does not label its photos or drawings. Use edges in
    both directions, outside the recorded text boxes, as evidence of a picture.
    Leave uncertain regions alone: broad paper gradients, simple rules, areas
    touching the scan margin and crops that overlap editable text are excluded.
    """
    if page.rotation:
        # Text trace and displayed pixels use different coordinates on a
        # rotated page. Leave those pages on the previous extraction path.
        return []
    raster = raster & page.rect
    if raster.is_empty:
        return []
    scale = min(
        config.ocr_embedded_picture_analysis_dpi / 72,
        config.ocr_embedded_picture_max_side / max(raster.width, raster.height),
    )
    tile = round(config.ocr_embedded_picture_tile * scale)
    if scale <= 0 or tile < 3:
        return []
    matrix = pymupdf.Matrix(scale, scale)
    pix = page.get_pixmap(matrix=matrix, clip=raster, colorspace=pymupdf.csGRAY)
    width, height = pix.width, pix.height
    mask = bytearray(width * height)
    for bound in blocked:
        pad = config.ocr_embedded_picture_text_padding
        rect = ((bound + (-pad, -pad, pad, pad)) * matrix).irect
        x0, x1 = max(0, rect.x0 - pix.x), min(width, rect.x1 - pix.x)
        if x0 >= x1:
            continue
        strip = b"\x01" * (x1 - x0)
        for y in range(max(0, rect.y0 - pix.y), min(height, rect.y1 - pix.y)):
            mask[y * width + x0 : y * width + x1] = strip

    columns, rows = width // tile, height // tile
    edge_min = tile**2 * config.ocr_embedded_picture_edge_share
    active = _edges(pix.samples, mask, width, columns, rows, tile, edge_min, config)
    min_tiles = config.ocr_embedded_picture_min_tiles
    boxes = []
    for cells, horizontal, vertical in _components(active):
        if min(horizontal, vertical) < edge_min * min_tiles:
            continue
        xs, ys = zip(*cells, strict=True)
        left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
        span_x, span_y = right - left + 1, bottom - top + 1
        if min(span_x, span_y) < min_tiles:
            continue
        if left == 1 or top == 1 or right == columns - 2 or bottom == rows - 2:
            continue
        if len(cells) < span_x * span_y * config.ocr_embedded_picture_component_share:
            continue
        box = pymupdf.Rect(
            (left * tile + pix.x) / scale,
            (top * tile + pix.y) / scale,
            ((right + 1) * tile + pix.x) / scale,
            ((bottom + 1) * tile + pix.y) / scale,
        )
        if not any(box.intersects(bound) for bound in blocked):
            boxes.append(box)

    crops = []
    for box in sorted(boxes, key=lambda bound: -bound.get_area()):
        if any(box.intersects(prior) for prior in crops):
            continue  # An enclosing outline and its interior are one picture.
        crops.append(box)
    return [
        Picture(
            box.x0,
            box.y0,
            box.x1,
            box.y1,
            _crop_png(page, box, config),
        )
        for box in sorted(crops, key=lambda bound: (bound.y0, bound.x0))
    ]


def _crop_png(page: pymupdf.Page, box: pymupdf.Rect, config: LayoutConfig) -> bytes:
    """Use normal picture resolution, bounded by the larger OCR raster budget."""
    max_dpi = 72 * math.sqrt(config.ocr_max_pixels / box.get_area())
    dpi = max(1, min(config.image_dpi, int(max_dpi)))
    return page.get_pixmap(clip=box, dpi=dpi).tobytes("png")


def _edges(
    samples: bytes,
    mask: bytearray,
    width: int,
    columns: int,
    rows: int,
    tile: int,
    edge_min: float,
    config: LayoutConfig,
) -> dict[Cell, tuple[int, int]]:
    active = {}
    threshold = config.ocr_embedded_picture_contrast
    for row in range(1, rows - 1):
        for column in range(1, columns - 1):
            dx = dy = 0
            for y in range(row * tile, (row + 1) * tile):
                i0 = y * width + column * tile
                for i in range(i0, i0 + tile):
                    if mask[i]:
                        continue
                    if not (mask[i - 1] or mask[i + 1]):
                        dx += abs(samples[i - 1] - samples[i + 1]) >= threshold
                    if not (mask[i - width] or mask[i + width]):
                        dy += abs(samples[i - width] - samples[i + width]) >= threshold
            if max(dx, dy) >= edge_min:
                active[column, row] = (dx, dy)
    return active


def _components(active: dict[Cell, tuple[int, int]]) -> Iterator[tuple[list[Cell], int, int]]:
    """Yield 8-connected edge components, counting horizontal and vertical edges."""
    while active:
        seed, (horizontal, vertical) = active.popitem()
        cells = [seed]
        for x, y in cells:
            for ny in range(y - 1, y + 2):
                for nx in range(x - 1, x + 2):
                    counts = active.pop((nx, ny), None)
                    if counts is not None:
                        cells.append((nx, ny))
                        horizontal += counts[0]
                        vertical += counts[1]
        yield cells, horizontal, vertical
