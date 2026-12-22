"""Find text the PDF set in side-by-side columns.

A column region is a run of lines and pictures, top to bottom, that gutters
(vertical strips no text crosses) split into columns, each wide and long
enough to be running text. Read line by line across the page, the columns'
lines would interleave; each column is read to its end before the next one
instead.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from statistics import median

from pdf2doc.layout.analyze.rows import build_rows
from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.model import Picture, Row, Rule, Span

_Gap = tuple[float, float]


@dataclass
class ColumnContent:
    """What one column of a region holds, between x0 and x1."""

    x0: float
    x1: float
    rows: list[Row]
    pictures: list[Picture]
    rules: list[Rule]


@dataclass
class Columns:
    """A page's column regions, top to bottom, and what lies outside them."""

    regions: list[list[ColumnContent]]
    rows: list[Row]
    pictures: list[Picture]
    rules: list[Rule]


@dataclass
class _Part:
    """A segment of a row, or a whole picture, rule, or obstacle."""

    x0: float
    x1: float
    top: float
    base: float
    """The baseline of a row's text, or the bottom of anything else."""
    bottom: float
    size: float | None = None
    """Font size, for text."""
    spans: list[Span] = field(default_factory=list)


@dataclass
class _Item:
    """One thing on the page, in top-to-bottom order."""

    parts: list[_Part]
    source: Row | Picture | Rule | None
    """None for an obstacle, which no column region may cross."""

    @property
    def top(self) -> float:
        return min(part.top for part in self.parts)


# One column of a region: (index of the item, part of it) pairs, top to bottom.
_Column = list[tuple[int, _Part]]


def split_columns(
    rows: list[Row],
    pictures: list[Picture],
    rules: list[Rule],
    obstacles: list[tuple[float, float]],
    left: float,
    right: float,
    config: LayoutConfig,
) -> Columns:
    """Find the column regions among rows, pictures, and rules in the text
    area between left and right. Obstacles are the vertical extents of things
    no region may cross, such as tables."""
    if not rows:
        return Columns([], rows, pictures, rules)
    items = [
        *(_row_item(row) for row in rows),
        *(_box_item(p, p.x0, p.y0, p.x1, p.y1) for p in pictures),
        *(_box_item(r, r.x0, r.y, r.x1, r.y) for r in rules),
        *(_box_item(None, float("-inf"), y0, float("inf"), y1) for y0, y1 in obstacles),
    ]
    items.sort(key=lambda item: item.top)
    room = config.column_min_width * min(row.size for row in rows)

    regions: list[list[_Column]] = []
    start = 0
    while start < len(items):
        found = _region(items, start, left + room, right - room, config)
        if found is None:
            start += 1
            continue
        start, columns = found
        regions.append(columns)

    claimed = {id(items[index].source) for columns in regions for c in columns for index, _ in c}
    return Columns(
        regions=[[_content(column, items, config) for column in columns] for columns in regions],
        rows=[row for row in rows if id(row) not in claimed],
        pictures=[p for p in pictures if id(p) not in claimed],
        rules=[r for r in rules if id(r) not in claimed],
    )


def _row_item(row: Row) -> _Item:
    parts = []
    for number, segment in enumerate(row.segments):
        spans = list(segment.spans)
        if number == 0 and row.bullet is not None:
            spans.insert(0, row.bullet)
        parts.append(
            _Part(
                x0=min(s.x0 for s in spans),
                x1=max(s.x1 for s in spans),
                top=min(s.y0 for s in spans),
                base=row.baseline,
                bottom=max(s.y1 for s in spans),
                size=row.size,
                spans=spans,
            )
        )
    return _Item(parts, row)


def _box_item(source: Picture | Rule | None, x0: float, y0: float, x1: float, y1: float) -> _Item:
    return _Item([_Part(x0, x1, top=y0, base=y1, bottom=y1)], source)


def _region(
    items: list[_Item], start: int, low: float, high: float, config: LayoutConfig
) -> tuple[int, list[_Column]] | None:
    """The longest run of items from start that gutters split into columns,
    as the index after its last item and its columns; None if there is none.

    A gutter must leave room for a column on either side: it lies between low
    and high. The run ends once no free strip can hold one, since adding items
    only narrows the strips.
    """
    narrowest = config.column_min_gutter
    free: list[_Gap] = [(float("-inf"), float("inf"))]
    best = None
    for end in range(start, len(items)):
        free = _subtract(free, items[end].parts)
        if not any(min(g1, high) - max(g0, low) >= narrowest for g0, g1 in free):
            break
        gutters = [g for g in free if low <= g[0] and g[1] <= high and g[1] - g[0] >= narrowest]
        columns = _split(items, start, end + 1, gutters, config) if gutters else None
        if columns is not None:
            best = end + 1, columns
    if best is None:
        return None
    end, columns = best
    above = items[start - 1] if start > 0 else None
    below = items[end] if end < len(items) else None
    columns = _trim_bottom(_trim_top(columns, above, config), below, config)
    if not _are_columns(columns, config):
        return None
    return end, columns


def _subtract(free: list[_Gap], parts: list[_Part]) -> list[_Gap]:
    for part in parts:
        remaining = []
        for g0, g1 in free:
            if part.x1 <= g0 or part.x0 >= g1:
                remaining.append((g0, g1))
                continue
            if part.x0 > g0:
                remaining.append((g0, part.x0))
            if part.x1 < g1:
                remaining.append((part.x1, g1))
        free = remaining
    return free


def _split(
    items: list[_Item], start: int, end: int, gutters: list[_Gap], config: LayoutConfig
) -> list[_Column] | None:
    """Columns of items[start:end] between gutters, every one of them wide
    and long enough. A narrow gutter may only separate words that happen to
    line up, so the widest gutters are tried first, then fewer of them."""
    widest = sorted(gutters, key=lambda g: g[1] - g[0], reverse=True)
    for count in range(len(widest), 0, -1):
        chosen = sorted(widest[:count])
        columns: list[_Column] = [[] for _ in range(count + 1)]
        for index in range(start, end):
            for part in items[index].parts:
                columns[sum(part.x0 >= g1 for _, g1 in chosen)].append((index, part))
        if _are_columns(columns, config):
            return columns
    return None


def _are_columns(columns: list[_Column], config: LayoutConfig) -> bool:
    """Whether every one of columns is wide and long enough. A column split
    into pieces on most lines holds a table, so it needs a column of running
    text beside it; otherwise the columns are parts of one wide table."""
    if not all(_is_column(column, config) for column in columns):
        return False
    if not any(_is_split(column, config) for column in columns):
        return True
    return any(_is_running_text(column, config) for column in columns)


def _is_column(column: _Column, config: LayoutConfig) -> bool:
    lines = {index for index, part in column if part.size is not None}
    if len(lines) < config.column_min_lines:
        return False
    width = max(p.x1 for _, p in column) - min(p.x0 for _, p in column)
    return width >= config.column_min_width * _size(column)


def _is_split(column: _Column, config: LayoutConfig) -> bool:
    pieces = Counter(index for index, part in column if part.size is not None)
    split = sum(count > 1 for count in pieces.values())
    return split > config.column_max_split * len(pieces)


def _is_running_text(column: _Column, config: LayoutConfig) -> bool:
    """Whether the column's lines are mostly whole and as wide as a column,
    not short pieces such as dates."""
    if _is_split(column, config):
        return False
    lines: dict[int, list[_Part]] = {}
    for index, part in column:
        if part.size is not None:
            lines.setdefault(index, []).append(part)
    widths = [max(p.x1 for p in parts) - min(p.x0 for p in parts) for parts in lines.values()]
    return median(widths) >= config.column_min_width * _size(column)


def _size(column: _Column) -> float:
    return median(part.size for _, part in column if part.size is not None)


def _trim_top(columns: list[_Column], above: _Item | None, config: LayoutConfig) -> list[_Column]:
    """Leave out lines at the top that continue the text above the columns:
    they follow it closely, are set apart from their column by a blank gap,
    and have no column beside them."""
    if above is None:
        return columns
    edge = max(part.bottom for part in above.parts)
    cuts = [k for k in _indices(columns)[1:] if _separates(columns, k, edge, config, upper=True)]
    if not cuts:
        return columns
    return [[(i, p) for i, p in column if i >= cuts[-1]] for column in columns]


def _trim_bottom(
    columns: list[_Column], below: _Item | None, config: LayoutConfig
) -> list[_Column]:
    """Leave out lines at the bottom that lead into the text below the
    columns, as _trim_top does at the top. Without text right below, lines
    at the bottom of one column are the end of that column."""
    if below is None:
        return columns
    edge = below.top
    cuts = [k for k in _indices(columns)[1:] if _separates(columns, k, edge, config, upper=False)]
    if not cuts:
        return columns
    return [[(i, p) for i, p in column if i < cuts[0]] for column in columns]


def _indices(columns: list[_Column]) -> list[int]:
    return sorted({index for column in columns for index, _ in column})


def _separates(
    columns: list[_Column], cut: int, edge: float, config: LayoutConfig, *, upper: bool
) -> bool:
    """Whether the items before cut (upper) or from cut on (not upper) are
    text outside the columns: entirely above or below the rest, no columns of
    their own, apart from their column by a blank gap, and close to the text
    outside, which ends or starts at edge."""
    above = [[(i, p) for i, p in column if i < cut] for column in columns]
    below = [[(i, p) for i, p in column if i >= cut] for column in columns]
    if min(p.top for c in below for _, p in c) < max(p.base for c in above for _, p in c):
        return False
    dropped = above if upper else below
    if _are_columns(dropped, config):
        return False
    for column, before, after in zip(columns, above, below, strict=True):
        if not (before if upper else after):
            continue
        if not before or not after:
            return False
        limit = config.column_edge_gap * _size(column)
        if after[0][1].top - max(p.bottom for _, p in before) <= limit:
            return False
        outside = (
            min(p.top for _, p in before) - edge
            if upper
            else edge - max(p.bottom for _, p in after)
        )
        if outside > limit:
            return False
    return True


def _content(column: _Column, items: list[_Item], config: LayoutConfig) -> ColumnContent:
    sources = [items[index].source for index, _ in column]
    return ColumnContent(
        x0=min(part.x0 for _, part in column),
        x1=max(part.x1 for _, part in column),
        rows=build_rows([span for _, part in column for span in part.spans], config),
        pictures=[s for s in sources if isinstance(s, Picture)],
        rules=[s for s in sources if isinstance(s, Rule)],
    )
