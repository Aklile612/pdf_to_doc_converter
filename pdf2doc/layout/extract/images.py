"""Raster images placed on the page."""

from __future__ import annotations

import pymupdf

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.model import Picture

_DOCX_IMAGE_TYPES = frozenset({"png", "jpeg", "jpg", "gif", "bmp", "tiff", "tif"})


def extract_picture(page: pymupdf.Page, block: dict, config: LayoutConfig) -> Picture | None:
    """Turn an image block into a Picture, re-rendering formats Word cannot embed."""
    x0, y0, x1, y1 = block["bbox"]
    if x1 - x0 < config.min_image_side or y1 - y0 < config.min_image_side:
        return None
    data = block.get("image")
    if not data or str(block.get("ext", "")).lower() not in _DOCX_IMAGE_TYPES:
        clip = pymupdf.Rect(x0, y0, x1, y1)
        data = page.get_pixmap(clip=clip, dpi=config.image_dpi).tobytes("png")
    return Picture(x0, y0, x1, y1, data)
