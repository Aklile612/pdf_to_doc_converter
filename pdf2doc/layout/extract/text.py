"""Text spans and the links that cover them."""

from __future__ import annotations

from dataclasses import replace
from itertools import groupby

import pymupdf

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.fonts import FLAG_SUPERSCRIPT, FontInfo, clean_text, resolve_font
from pdf2doc.layout.model import Span

LINK_MARKER = "(link)"

_TEXT_FLAGS = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_LIGATURES

Link = tuple[pymupdf.Rect, str]


def uri_links(page: pymupdf.Page) -> list[Link]:
    """The page's web links, as (area, url)."""
    return [
        (pymupdf.Rect(link["from"]), link["uri"])
        for link in page.get_links()
        if link.get("kind") == pymupdf.LINK_URI and link.get("uri")
    ]


def read_text(page: pymupdf.Page, links: list[Link]) -> tuple[list[Span], list[Span], list[dict]]:
    """Return the page's text spans, its icon-font spans, and its image blocks.

    Character boxes are only needed to split spans at link boundaries, so the
    costlier "rawdict" extraction is used only on pages that have links.
    """
    spans: list[Span] = []
    icons: list[Span] = []
    images: list[dict] = []
    mode = "rawdict" if links else "dict"
    for block in page.get_text(mode, flags=_TEXT_FLAGS)["blocks"]:
        if block["type"] == 1:
            images.append(block)
            continue
        for line in block["lines"]:
            if abs(line["dir"][1]) > 1e-3 or line["dir"][0] <= 0:
                continue
            for raw in line["spans"]:
                for span in _spans(raw, links):
                    (icons if span.font.is_icon else spans).append(span)
    return spans, icons, images


def link_markers(
    spans: list[Span], icons: list[Span], links: list[Link], config: LayoutConfig
) -> list[Span]:
    """Links whose only content is an icon would vanish with the icon, so they
    get a short text marker in the surrounding font instead."""
    linked = {span.link for span in spans if span.link}
    markers = []
    for rect, uri in links:
        if uri in linked:
            continue
        icon = next(
            (i for i in icons if rect.contains(pymupdf.Point(i.center_x, i.center_y))), None
        )
        if icon is not None:
            host = _nearest_text_font(spans, icon, config)
            markers.append(replace(icon, text=f" {LINK_MARKER}", font=host, link=uri))
            linked.add(uri)
    return markers


def _spans(raw: dict, links: list[Link]) -> list[Span]:
    """Build spans from one extracted span, split wherever a link starts or ends."""
    font = resolve_font(raw["font"], raw["flags"])
    color = raw["color"]
    base = Span(
        text="",
        x0=raw["bbox"][0],
        y0=raw["bbox"][1],
        x1=raw["bbox"][2],
        y1=raw["bbox"][3],
        baseline=raw["origin"][1],
        size=raw["size"],
        font=font,
        color=f"{color:06X}" if color else None,
        superscript=bool(raw["flags"] & FLAG_SUPERSCRIPT),
    )

    if "chars" not in raw:
        return _keep(replace(base, text=raw["text"]))

    pieces = []
    for uri, group in groupby(raw["chars"], key=lambda char: _link_at(char["bbox"], links)):
        chars = list(group)
        piece = replace(
            base,
            text="".join(char["c"] for char in chars),
            x0=chars[0]["bbox"][0],
            x1=chars[-1]["bbox"][2],
            link=uri,
        )
        pieces.extend(_keep(piece))
    return pieces


def _keep(span: Span) -> list[Span]:
    if not span.font.is_icon:
        span.text = clean_text(span.text)
    return [span] if span.text.strip() else []


def _link_at(bbox: tuple[float, float, float, float], links: list[Link]) -> str | None:
    point = pymupdf.Point((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
    return next((uri for rect, uri in links if rect.contains(point)), None)


def _nearest_text_font(spans: list[Span], target: Span, config: LayoutConfig) -> FontInfo:
    same_row = [
        s
        for s in spans
        if abs(s.baseline - target.baseline) <= config.row_baseline_tolerance * s.size
    ]
    pool = same_row or spans
    if not pool:
        return replace(target.font, family="Arial", is_icon=False)
    nearest = min(pool, key=lambda s: abs(s.center_x - target.center_x))
    return replace(nearest.font, bold=False, italic=False)
