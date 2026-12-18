"""Bordered tables: their grid and the text in each cell."""

from __future__ import annotations

import pymupdf

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.extract.drawings import Edge
from pdf2doc.layout.geometry import overlap
from pdf2doc.layout.model import RotatedLine, Rule, Span, TableBox, TableCell

Box = tuple[float, float, float, float]

# PyMuPDF 2.x detects tables with a layout model that runs on many cores by
# default (use_layout=True), which is slow and leaves no cores for extracting
# pages in parallel. We only need its line-based grid detection, so we turn the
# model off. The argument does not exist before PyMuPDF 2.x, where the line
# strategy is already the default, so we detect support once and fall back.
_use_layout_off: dict[str, bool] | None = None


def _find_tables(page: pymupdf.Page):
    global _use_layout_off
    if _use_layout_off is None:
        try:
            tables = page.find_tables(use_layout=False)
            _use_layout_off = {"use_layout": False}
            return tables
        except TypeError:
            _use_layout_off = {}
    return page.find_tables(**_use_layout_off)


def find_tables(
    page: pymupdf.Page,
    spans: list[Span],
    edges: tuple[list[Edge], list[Edge]],
    config: LayoutConfig,
) -> list[TableBox]:
    """Bordered tables on the page, with the spans that fall in each cell."""
    tables = []
    for found in _find_tables(page).tables:
        boxes = [
            cell
            for row in found.rows
            for cell in row.cells
            if cell is not None
            and cell[2] - cell[0] >= config.min_cell_side
            and cell[3] - cell[1] >= config.min_cell_side
        ]
        if len(boxes) < 2:
            continue
        col_edges = _cluster([v for c in boxes for v in (c[0], c[2])], config)
        row_edges = _cluster([v for c in boxes for v in (c[1], c[3])], config)
        if len(col_edges) < 2 or len(row_edges) < 2:
            continue
        snapped_cols, snapped_rows = _snap_outer_edges(col_edges, row_edges, *edges)
        cells = []
        for box in boxes:
            snapped = _snap_box(box, (col_edges, row_edges), (snapped_cols, snapped_rows), config)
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


def place_in_cells(tables: list[TableBox], rotated: list[RotatedLine]) -> list[RotatedLine]:
    """Move each vertical line (rotated 90 or 270 degrees) that sits inside a
    table cell into that cell, so it becomes a vertical cell rather than a
    label floating over the table. Return the lines left outside any cell."""
    remaining = []
    for line in rotated:
        cell = _cell_at(tables, line) if line.rotation in (90, 270) else None
        if cell is None:
            remaining.append(line)
            continue
        cell.spans.extend(line.spans)
        cell.rotation = line.rotation
    return remaining


def _cell_at(tables: list[TableBox], line: RotatedLine) -> TableCell | None:
    cx, cy = (line.x0 + line.x1) / 2, (line.y0 + line.y1) / 2
    for table in tables:
        for cell in table.cells:
            if cell.x0 <= cx <= cell.x1 and cell.y0 <= cy <= cell.y1:
                return cell
    return None


def contains_span(table: TableBox, span: Span) -> bool:
    return table.x0 <= span.center_x <= table.x1 and table.y0 <= span.center_y <= table.y1


def contains_rule(table: TableBox, rule: Rule, config: LayoutConfig) -> bool:
    margin = config.edge_merge
    return (
        table.y0 - margin <= rule.y <= table.y1 + margin
        and rule.x0 >= table.x0 - margin
        and rule.x1 <= table.x1 + margin
    )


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
    down = [x for x, a, b in vertical if overlap(a, b, y0, y1) >= 0.5 * height]
    new_x0 = max((x for x in down if x <= x0 + 1.0), default=x0)
    new_x1 = min((x for x in down if x >= x1 - 1.0), default=x1)

    width = new_x1 - new_x0
    across = [y for y, a, b in horizontal if overlap(a, b, new_x0, new_x1) >= 0.5 * width]
    new_y0 = max((y for y in across if y <= y0 + 1.0), default=y0)
    new_y1 = min((y for y in across if y >= y1 - 1.0), default=y1)

    return [new_x0, *col_edges[1:-1], new_x1], [new_y0, *row_edges[1:-1], new_y1]


def _snap_box(
    box: Box,
    grid: tuple[list[float], list[float]],
    snapped: tuple[list[float], list[float]],
    config: LayoutConfig,
) -> Box:
    """Move the sides of a cell that lie on the table's outer edge onto the
    snapped outer edge."""
    (cols, rows), (snapped_cols, snapped_rows) = grid, snapped
    x0, y0, x1, y1 = box
    merge = config.edge_merge
    return (
        snapped_cols[0] if abs(x0 - cols[0]) <= merge else x0,
        snapped_rows[0] if abs(y0 - rows[0]) <= merge else y0,
        snapped_cols[-1] if abs(x1 - cols[-1]) <= merge else x1,
        snapped_rows[-1] if abs(y1 - rows[-1]) <= merge else y1,
    )


def _table_cell(
    box: Box, col_edges: list[float], row_edges: list[float], spans: list[Span]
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


def _cluster(values: list[float], config: LayoutConfig) -> list[float]:
    edges: list[float] = []
    for value in sorted(values):
        if edges and value - edges[-1] <= config.edge_merge:
            continue
        edges.append(value)
    return edges


def _nearest(edges: list[float], value: float) -> int:
    return min(range(len(edges)), key=lambda i: abs(edges[i] - value))
