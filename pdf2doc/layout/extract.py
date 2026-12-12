"""Extract positioned text, rules, links, images, and tables from a PDF page."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from itertools import groupby

import pymupdf

from pdf2doc.layout.fonts import FLAG_SUPERSCRIPT, FontInfo, clean_text, resolve_font

LINK_MARKER = "(link)"

_TEXT_FLAGS = pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_LIGATURES
_MAX_RULE_THICKNESS = 2.0
_MIN_RULE_LENGTH = 10.0
_MIN_IMAGE_SIDE = 4.0
_MAX_EDGE_THICKNESS = 2.5
_EDGE_MERGE = 2.5
_MIN_CELL_SIDE = 3.0
_DOCX_IMAGE_TYPES = frozenset({"png", "jpeg", "jpg", "gif", "bmp", "tiff", "tif"})

Link = tuple[pymupdf.Rect, str]
Edge = tuple[float, float, float]


@dataclass
class Span:
    """A run of text with uniform formatting at a known position."""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    baseline: float
    size: float
    font: FontInfo
    color: str | None
    superscript: bool = False
    link: str | None = None
    underline: bool = False

    @property
    def center_x(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def center_y(self) -> float:
        return (self.y0 + self.y1) / 2


@dataclass
class Rule:
    """A thin horizontal line drawn on the page."""

    x0: float
    x1: float
    y: float
    thickness: float
    color: str | None


@dataclass
class Picture:
    """A raster image placed on the page."""

    x0: float
    y0: float
    x1: float
    y1: float
    data: bytes


@dataclass
class TableCell:
    """One (possibly merged) cell of a bordered table."""

    row: int
    col: int
    row_span: int
    col_span: int
    x0: float
    y0: float
    x1: float
    y1: float
    spans: list[Span] = field(default_factory=list)


@dataclass
class TableBox:
    """A bordered table: grid edges and its cells."""

    x0: float
    y0: float
    x1: float
    y1: float
    col_edges: list[float]
    row_edges: list[float]
    cells: list[TableCell]


@dataclass
class PageContent:
    """Everything extracted from one page, in PDF points (origin top-left)."""

    width: float
    height: float
    spans: list[Span]
    rules: list[Rule]
    pictures: list[Picture]
    tables: list[TableBox]


def extract_page(page: pymupdf.Page) -> PageContent:
    """Extract the content of one PDF page."""
    links = _uri_links(page)
    spans: list[Span] = []
    icons: list[Span] = []
    pictures: list[Picture] = []

    # Character boxes are only needed to split spans at link boundaries, so the
    # costlier "rawdict" extraction is used only on pages that have links.
    mode = "rawdict" if links else "dict"
    for block in page.get_text(mode, flags=_TEXT_FLAGS)["blocks"]:
        if block["type"] == 1:
            picture = _picture(page, block)
            if picture is not None:
                pictures.append(picture)
            continue
        for line in block["lines"]:
            if abs(line["dir"][1]) > 1e-3 or line["dir"][0] <= 0:
                continue
            for raw in line["spans"]:
                for span in _spans(raw, links):
                    (icons if span.font.is_icon else spans).append(span)
    spans.extend(_link_markers(spans, icons, links))

    drawings = page.get_drawings()
    rules = _underline_spans(spans, _rules(drawings))
    tables = _tables(page, spans, _edges(drawings))
    if tables:
        spans = [s for s in spans if not any(_inside(s, t) for t in tables)]
        rules = [r for r in rules if not any(_rule_inside(r, t) for t in tables)]

    return PageContent(
        width=page.rect.width,
        height=page.rect.height,
        spans=spans,
        rules=rules,
        pictures=pictures,
        tables=tables,
    )


def _uri_links(page: pymupdf.Page) -> list[Link]:
    return [
        (pymupdf.Rect(link["from"]), link["uri"])
        for link in page.get_links()
        if link.get("kind") == pymupdf.LINK_URI and link.get("uri")
    ]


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


def _link_markers(spans: list[Span], icons: list[Span], links: list[Link]) -> list[Span]:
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
            host = _nearest_text_font(spans, icon)
            markers.append(replace(icon, text=f" {LINK_MARKER}", font=host, link=uri))
            linked.add(uri)
    return markers


def _nearest_text_font(spans: list[Span], target: Span) -> FontInfo:
    same_row = [s for s in spans if abs(s.baseline - target.baseline) <= 0.4 * s.size]
    pool = same_row or spans
    if not pool:
        return replace(target.font, family="Arial", is_icon=False)
    nearest = min(pool, key=lambda s: abs(s.center_x - target.center_x))
    return replace(nearest.font, bold=False, italic=False)


def _rules(drawings: list[dict]) -> list[Rule]:
    rules = []
    for drawing in drawings:
        rect = drawing["rect"]
        if rect.width < _MIN_RULE_LENGTH or rect.height > _MAX_RULE_THICKNESS:
            continue
        stroke = drawing.get("width") or 0.0
        thickness = max(rect.height, stroke, 0.25)
        rgb = drawing.get("color") or drawing.get("fill")
        rules.append(Rule(rect.x0, rect.x1, (rect.y0 + rect.y1) / 2, thickness, _hex_rgb(rgb)))
    return rules


def _edges(drawings: list[dict]) -> tuple[list[Edge], list[Edge]]:
    """Every straight vertical and horizontal stroke on the page, as
    (position, start, end), used to find a table's true outer border."""
    vertical: list[Edge] = []
    horizontal: list[Edge] = []
    for drawing in drawings:
        stroked = drawing.get("color") is not None
        for item in drawing["items"]:
            if item[0] == "l":
                p1, p2 = item[1], item[2]
                if abs(p1.x - p2.x) <= 1.0:
                    vertical.append((p1.x, min(p1.y, p2.y), max(p1.y, p2.y)))
                elif abs(p1.y - p2.y) <= 1.0:
                    horizontal.append((p1.y, min(p1.x, p2.x), max(p1.x, p2.x)))
            elif item[0] == "re":
                rect = item[1]
                if rect.width <= _MAX_EDGE_THICKNESS:
                    vertical.append(((rect.x0 + rect.x1) / 2, rect.y0, rect.y1))
                elif rect.height <= _MAX_EDGE_THICKNESS:
                    horizontal.append(((rect.y0 + rect.y1) / 2, rect.x0, rect.x1))
                elif stroked:
                    vertical += [(rect.x0, rect.y0, rect.y1), (rect.x1, rect.y0, rect.y1)]
                    horizontal += [(rect.y0, rect.x0, rect.x1), (rect.y1, rect.x0, rect.x1)]
    return vertical, horizontal


def _underline_spans(spans: list[Span], rules: list[Rule]) -> list[Rule]:
    """Turn rules drawn just under text into underlines; return the rest."""
    remaining = []
    for rule in rules:
        hits = [
            s
            for s in spans
            if s.baseline - 1.0 <= rule.y <= s.y1 + 0.3 * s.size
            and _overlap(s.x0, s.x1, rule.x0, rule.x1) >= 0.5 * (s.x1 - s.x0)
        ]
        covered = sum(s.x1 - s.x0 for s in hits)
        if hits and rule.x1 - rule.x0 <= covered + 0.5 * max(s.size for s in hits):
            for span in hits:
                span.underline = True
        else:
            remaining.append(rule)
    return remaining


def _picture(page: pymupdf.Page, block: dict) -> Picture | None:
    x0, y0, x1, y1 = block["bbox"]
    if x1 - x0 < _MIN_IMAGE_SIDE or y1 - y0 < _MIN_IMAGE_SIDE:
        return None
    data = block.get("image")
    if not data or str(block.get("ext", "")).lower() not in _DOCX_IMAGE_TYPES:
        data = page.get_pixmap(clip=pymupdf.Rect(x0, y0, x1, y1), dpi=150).tobytes("png")
    return Picture(x0, y0, x1, y1, data)


def _tables(
    page: pymupdf.Page, spans: list[Span], edges: tuple[list[Edge], list[Edge]]
) -> list[TableBox]:
    tables = []
    for found in page.find_tables().tables:
        boxes = [
            cell
            for row in found.rows
            for cell in row.cells
            if cell is not None
            and cell[2] - cell[0] >= _MIN_CELL_SIDE
            and cell[3] - cell[1] >= _MIN_CELL_SIDE
        ]
        if len(boxes) < 2:
            continue
        col_edges = _cluster([v for c in boxes for v in (c[0], c[2])])
        row_edges = _cluster([v for c in boxes for v in (c[1], c[3])])
        if len(col_edges) < 2 or len(row_edges) < 2:
            continue
        snapped_cols, snapped_rows = _snap_outer_edges(col_edges, row_edges, *edges)
        cells = []
        for box in boxes:
            snapped = _snap_box(box, col_edges, row_edges, snapped_cols, snapped_rows)
            cells.append(_table_cell(snapped, snapped_cols, snapped_rows, spans))
        tables.append(
            TableBox(
                x0=snapped_cols[0],
                y0=snapped_rows[0],
                x1=snapped_cols[-1],
                y1=snapped_rows[-1],
                col_edges=snapped_cols,
                row_edges=snapped_rows,
                cells=cells,
            )
        )
    return tables


def _snap_outer_edges(
    col_edges: list[float],
    row_edges: list[float],
    vertical: list[Edge],
    horizontal: list[Edge],
) -> tuple[list[float], list[float]]:
    """Move a table's outer edges onto the nearest drawn border line.

    PyMuPDF reports interior grid lines exactly but can clip the outer
    boundary to the text inside the table.
    """
    x0, x1, y0, y1 = col_edges[0], col_edges[-1], row_edges[0], row_edges[-1]
    height = y1 - y0
    down = [x for x, a, b in vertical if _overlap(a, b, y0, y1) >= 0.5 * height]
    new_x0 = max((x for x in down if x <= x0 + 1.0), default=x0)
    new_x1 = min((x for x in down if x >= x1 - 1.0), default=x1)

    width = new_x1 - new_x0
    across = [y for y, a, b in horizontal if _overlap(a, b, new_x0, new_x1) >= 0.5 * width]
    new_y0 = max((y for y in across if y <= y0 + 1.0), default=y0)
    new_y1 = min((y for y in across if y >= y1 - 1.0), default=y1)

    return [new_x0, *col_edges[1:-1], new_x1], [new_y0, *row_edges[1:-1], new_y1]


def _snap_box(
    box: tuple[float, float, float, float],
    col_edges: list[float],
    row_edges: list[float],
    snapped_cols: list[float],
    snapped_rows: list[float],
) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = box
    return (
        snapped_cols[0] if abs(x0 - col_edges[0]) <= _EDGE_MERGE else x0,
        snapped_rows[0] if abs(y0 - row_edges[0]) <= _EDGE_MERGE else y0,
        snapped_cols[-1] if abs(x1 - col_edges[-1]) <= _EDGE_MERGE else x1,
        snapped_rows[-1] if abs(y1 - row_edges[-1]) <= _EDGE_MERGE else y1,
    )


def _table_cell(
    box: tuple[float, float, float, float],
    col_edges: list[float],
    row_edges: list[float],
    spans: list[Span],
) -> TableCell:
    x0, y0, x1, y1 = box
    col, col_end = _nearest(col_edges, x0), _nearest(col_edges, x1)
    row, row_end = _nearest(row_edges, y0), _nearest(row_edges, y1)
    inside = [s for s in spans if x0 <= s.center_x <= x1 and y0 <= s.center_y <= y1]
    return TableCell(
        row=row,
        col=col,
        row_span=max(1, row_end - row),
        col_span=max(1, col_end - col),
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        spans=inside,
    )


def _cluster(values: list[float]) -> list[float]:
    edges: list[float] = []
    for value in sorted(values):
        if edges and value - edges[-1] <= _EDGE_MERGE:
            continue
        edges.append(value)
    return edges


def _nearest(edges: list[float], value: float) -> int:
    return min(range(len(edges)), key=lambda i: abs(edges[i] - value))


def _inside(span: Span, table: TableBox) -> bool:
    return table.x0 <= span.center_x <= table.x1 and table.y0 <= span.center_y <= table.y1


def _rule_inside(rule: Rule, table: TableBox) -> bool:
    return (
        table.y0 - _EDGE_MERGE <= rule.y <= table.y1 + _EDGE_MERGE
        and rule.x0 >= table.x0 - _EDGE_MERGE
        and rule.x1 <= table.x1 + _EDGE_MERGE
    )


def _overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def _hex_rgb(rgb: tuple[float, ...] | None) -> str | None:
    if not rgb or len(rgb) < 3:
        return None
    r, g, b = (round(max(0.0, min(1.0, c)) * 255) for c in rgb[:3])
    return None if (r, g, b) == (0, 0, 0) else f"{r:02X}{g:02X}{b:02X}"
