"""Reconstruct paragraphs, tab stops, bullets, and spacing from positioned spans.

Vertical positions use a cursor model: each block has an ideal top taken from
the PDF and a height it will occupy in Word, and its space-before is the gap
between the cursor and that ideal top. This keeps every block on the page
where the PDF put it without accumulating drift.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field, replace
from typing import Union

from pdf2doc.layout.extract import PageContent, Picture, Rule, Span, TableBox, TableCell

BULLETS = frozenset("•◦▪▫‣●○■□►▸▹–—-*·∙⁃✓✔➢➤")

DESCENT = 0.21
DEFAULT_PITCH = 1.2
CELL_PADDING = 5.4

_ROW_BASELINE_TOLERANCE = 0.4
_SEGMENT_GAP = 1.5
_WORD_GAP = 0.15
_MAX_LINE_PITCH = 1.7
_PITCH_TOLERANCE = 0.25
_INDENT_TOLERANCE = 2.5
_EDGE_TOLERANCE = 3.0
_SHARED_EDGE_TOLERANCE = 1.0
_JUSTIFY_TOLERANCE = 1.5
_CENTER_TOLERANCE = 2.0
_MAX_BORDER_SPACE = 31.0
_RULE_LINE = 1.0


@dataclass
class Segment:
    """Spans on one row that read as a single run of text."""

    spans: list[Span]

    @property
    def x0(self) -> float:
        return self.spans[0].x0

    @property
    def x1(self) -> float:
        return self.spans[-1].x1

    @property
    def text(self) -> str:
        return "".join(s.text for s in self.spans)


@dataclass
class Row:
    """One visual line of text, split into horizontally separated segments."""

    segments: list[Segment]
    baseline: float
    size: float
    bullet: Span | None = None

    @property
    def x0(self) -> float:
        return self.segments[0].x0

    @property
    def x1(self) -> float:
        return self.segments[-1].x1

    @property
    def text(self) -> str:
        return " ".join(seg.text for seg in self.segments)


@dataclass
class TabStop:
    position: float
    align: str


@dataclass
class Paragraph:
    rows: list[Row]
    is_bullet: bool
    alignment: str = "left"
    left_indent: float = 0.0
    first_line_indent: float = 0.0
    tab_stops: list[TabStop] = field(default_factory=list)
    line_pitch: float = 0.0
    space_before: float = 0.0
    border: Rule | None = None
    border_space: float = 0.0
    page_break_before: bool = False

    @property
    def size(self) -> float:
        return self.rows[0].size

    @property
    def first_baseline(self) -> float:
        return self.rows[0].baseline

    @property
    def last_baseline(self) -> float:
        return self.rows[-1].baseline

    @property
    def top(self) -> float:
        return self.first_baseline - self.line_pitch + DESCENT * self.size

    @property
    def height(self) -> float:
        extra = self.border_space + self.border.thickness if self.border else 0.0
        return len(self.rows) * self.line_pitch + extra


@dataclass
class TableBlock:
    table: TableBox
    cells: dict[tuple[int, int], list[Paragraph]]
    space_before: float = 0.0
    page_break_before: bool = False

    @property
    def top(self) -> float:
        return self.table.y0

    @property
    def height(self) -> float:
        return self.table.y1 - self.table.y0


@dataclass
class PictureBlock:
    picture: Picture
    left_indent: float
    space_before: float = 0.0
    page_break_before: bool = False

    @property
    def top(self) -> float:
        return self.picture.y0

    @property
    def height(self) -> float:
        return self.picture.y1 - self.picture.y0


@dataclass
class RuleBlock:
    rule: Rule
    left_indent: float
    right_indent: float
    space_before: float = 0.0
    page_break_before: bool = False

    @property
    def top(self) -> float:
        return self.rule.y - _RULE_LINE

    @property
    def height(self) -> float:
        return _RULE_LINE + self.rule.thickness


Block = Union[Paragraph, TableBlock, PictureBlock, RuleBlock]


@dataclass
class PageLayout:
    width: float
    height: float
    blocks: list[Block]
    break_before: bool = True


def layout_page(content: PageContent, left: float, right: float) -> PageLayout:
    """Turn one page's extracted content into blocks in reading order.

    Spacing is assigned separately (assign_spacing) once the document's top
    margin is known.
    """
    paragraphs = build_paragraphs(build_rows(content.spans), left, right)
    rule_blocks = attach_rules(paragraphs, content.rules, left, right)
    tables = [_table_block(table) for table in content.tables]
    pictures = [PictureBlock(p, left_indent=max(0.0, p.x0 - left)) for p in content.pictures]

    blocks: list[Block] = [*paragraphs, *rule_blocks, *tables, *pictures]
    blocks.sort(key=lambda b: b.top)
    return PageLayout(width=content.width, height=content.height, blocks=blocks)


def build_rows(spans: list[Span]) -> list[Row]:
    """Group spans that share a baseline into rows, top to bottom."""
    groups: list[list[Span]] = []
    for span in sorted(spans, key=lambda s: (s.baseline, s.x0)):
        if groups and _same_row(groups[-1], span):
            groups[-1].append(span)
        else:
            groups.append([span])
    return [row for row in map(_make_row, groups) if row is not None]


def build_paragraphs(rows: list[Row], left: float, right: float) -> list[Paragraph]:
    """Merge wrapped rows into paragraphs and work out their formatting."""
    paragraphs: list[Paragraph] = []
    for row in rows:
        if paragraphs and _continues(paragraphs[-1], row, right):
            paragraphs[-1].rows.append(row)
        else:
            paragraphs.append(Paragraph(rows=[row], is_bullet=row.bullet is not None))
    right_edges = _shared_right_edges(rows)
    prefer_justify = _prefers_justify(paragraphs, right)
    for paragraph in paragraphs:
        _format(paragraph, left, right, right_edges, prefer_justify)
    return paragraphs


def _prefers_justify(paragraphs: list[Paragraph], right: float) -> bool:
    """Whether the page's wrapped lines run to the right edge (justified) more
    often than they stop clearly short of it (ragged right)."""
    justified = ragged = 0
    for paragraph in paragraphs:
        wrapped = paragraph.rows[:-1]
        if any(right - row.x1 > 2 * row.size for row in wrapped):
            ragged += 1
        elif len(wrapped) >= 2 and all(right - row.x1 <= _EDGE_TOLERANCE for row in wrapped):
            justified += 1
    return justified > ragged


def _shared_right_edges(rows: list[Row]) -> list[float]:
    """Right edges that the last segment of several rows ends on: text that
    is right-aligned to that edge, even when it is not the page margin."""
    ends = sorted(row.segments[-1].x1 for row in rows if len(row.segments) > 1)
    clusters: list[list[float]] = []
    for end in ends:
        if clusters and end - clusters[-1][-1] <= _SHARED_EDGE_TOLERANCE:
            clusters[-1].append(end)
        else:
            clusters.append([end])
    return [max(cluster) for cluster in clusters if len(cluster) >= 2]


def attach_rules(
    paragraphs: list[Paragraph], rules: list[Rule], left: float, right: float
) -> list[RuleBlock]:
    """Turn wide rules into bottom borders of the paragraph just above them;
    rules with nothing close above become standalone rule blocks."""
    standalone = []
    for rule in sorted(rules, key=lambda r: r.y):
        if rule.x1 - rule.x0 < 0.5 * (right - left):
            continue
        above = [p for p in paragraphs if p.rows[-1].baseline <= rule.y]
        owner = max(above, key=lambda p: p.last_baseline, default=None)
        if (
            owner is not None
            and owner.border is None
            and rule.y - owner.last_baseline <= 2.0 * owner.size
        ):
            owner.border = rule
            bottom = owner.last_baseline + DESCENT * owner.size
            space = rule.y - bottom - rule.thickness / 2
            owner.border_space = float(round(min(max(space, 0.0), _MAX_BORDER_SPACE)))
        else:
            standalone.append(RuleBlock(rule, max(0.0, rule.x0 - left), max(0.0, right - rule.x1)))
    return standalone


def join_continuation(previous: PageLayout, following: PageLayout, right: float) -> None:
    """If the first paragraph of following continues the last paragraph of
    previous (the PDF split it across the page break), merge them."""
    if not previous.blocks or not following.blocks:
        return
    head, tail = previous.blocks[-1], following.blocks[0]
    if not isinstance(head, Paragraph) or not isinstance(tail, Paragraph):
        return
    if head.border is not None or tail.is_bullet:
        return
    if _continues(head, tail.rows[0], right, check_pitch=False):
        head.rows.extend(tail.rows)
        following.blocks.pop(0)


def first_line_height(block: Block) -> float:
    """Vertical space the first line of block needs to fit on a page."""
    if isinstance(block, Paragraph):
        return block.line_pitch
    if isinstance(block, TableBlock):
        return block.table.row_edges[1] - block.table.row_edges[0]
    return block.height


def assign_spacing(blocks: list[Block], top: float) -> None:
    """Set each block's space-before so it lands at its PDF position."""
    cursor = top
    for block in blocks:
        start = max(cursor, block.top)
        block.space_before = start - cursor
        cursor = start + block.height


def _same_row(group: list[Span], span: Span) -> bool:
    anchor = max(group, key=lambda s: s.size)
    tolerance = _ROW_BASELINE_TOLERANCE * max(anchor.size, span.size)
    return abs(span.baseline - anchor.baseline) <= tolerance


def _make_row(spans: list[Span]) -> Row | None:
    ordered = _dedupe(sorted(spans, key=lambda s: s.x0))
    bullet, ordered = _split_bullet(ordered)
    if not ordered:
        return None

    segments = [Segment([ordered[0]])]
    for span in ordered[1:]:
        last = segments[-1].spans[-1]
        if span.x0 - last.x1 > _SEGMENT_GAP * max(last.size, span.size):
            segments.append(Segment([span]))
        else:
            segments[-1].spans.append(span)

    anchor = max(ordered, key=lambda s: s.size)
    return Row(segments, anchor.baseline, _dominant_size(ordered), bullet)


def _dedupe(spans: list[Span]) -> list[Span]:
    kept: list[Span] = []
    for span in spans:
        if kept and span.text == kept[-1].text and abs(span.x0 - kept[-1].x0) < 1.0:
            continue
        kept.append(span)
    return kept


def _split_bullet(spans: list[Span]) -> tuple[Span | None, list[Span]]:
    first = spans[0]
    stripped = first.text.lstrip()
    if not stripped or stripped[0] not in BULLETS:
        return None, spans
    rest_text = stripped[1:]
    if rest_text and not rest_text[0].isspace():
        return None, spans
    if not rest_text.strip():
        return (first, spans[1:]) if len(spans) > 1 else (None, spans)

    width_per_char = (first.x1 - first.x0) / max(len(first.text), 1)
    offset = len(first.text) - len(rest_text.lstrip())
    text_x0 = first.x0 + offset * width_per_char
    bullet = replace(first, text=stripped[0], x1=first.x0 + width_per_char)
    remainder = replace(first, text=rest_text.lstrip(), x0=text_x0)
    return bullet, [remainder, *spans[1:]]


def _dominant_size(spans: list[Span]) -> float:
    weight: dict[float, int] = {}
    for span in spans:
        key = round(span.size, 1)
        weight[key] = weight.get(key, 0) + len(span.text)
    return max(weight, key=weight.__getitem__)


def _continues(paragraph: Paragraph, row: Row, right: float, *, check_pitch: bool = True) -> bool:
    last = paragraph.rows[-1]
    if row.bullet is not None or len(row.segments) > 1 or len(last.segments) > 1:
        return False
    if abs(row.size - last.size) > 0.6:
        return False

    if check_pitch:
        pitch = row.baseline - last.baseline
        if pitch <= 0 or pitch > _MAX_LINE_PITCH * last.size:
            return False
        if len(paragraph.rows) >= 2:
            if abs(pitch - _pitch(paragraph.rows)) > _PITCH_TOLERANCE * last.size:
                return False

    if paragraph.is_bullet or len(paragraph.rows) >= 2:
        body_left = paragraph.rows[1].x0 if len(paragraph.rows) >= 2 else last.x0
        if abs(row.x0 - body_left) > _INDENT_TOLERANCE:
            return False
    elif abs(row.x0 - last.x0) > 4 * last.size:
        return False

    return _wrapped(last, row, right)


def _wrapped(previous: Row, row: Row, right: float) -> bool:
    """True if the first word of row would not have fit at the end of previous."""
    text = row.text
    words = text.split()
    if not words:
        return False
    letters = len(text) - text.count(" ")
    word_width = (row.x1 - row.x0) * len(words[0]) / max(letters, 1)
    return previous.x1 + _WORD_GAP * previous.size + word_width > right - 1.0


def _pitch(rows: list[Row]) -> float:
    return statistics.median(b.baseline - a.baseline for a, b in zip(rows, rows[1:]))


def _format(
    paragraph: Paragraph,
    left: float,
    right: float,
    right_edges: list[float],
    prefer_justify: bool,
) -> None:
    first = paragraph.rows[0]
    many = len(paragraph.rows) >= 2
    paragraph.line_pitch = _pitch(paragraph.rows) if many else DEFAULT_PITCH * first.size
    paragraph.tab_stops = [_tab_stop(seg, left, right, right_edges) for seg in first.segments[1:]]

    if paragraph.is_bullet:
        paragraph.left_indent = first.x0 - left
        paragraph.first_line_indent = first.bullet.x0 - first.x0
        justified = _is_justified(paragraph, right, prefer_justify)
        paragraph.alignment = "justify" if justified else "left"
        return

    if paragraph.tab_stops:
        paragraph.left_indent = first.segments[0].x0 - left
        return

    width = right - left
    if not many:
        center = (first.x0 + first.x1) / 2
        if first.x0 - left > 0.1 * width and abs(center - (left + right) / 2) <= _CENTER_TOLERANCE:
            paragraph.alignment = "center"
        elif abs(first.x1 - right) <= _EDGE_TOLERANCE and first.x0 - left > 0.4 * width:
            paragraph.alignment = "right"
        else:
            paragraph.left_indent = first.x0 - left
        return

    body_left = paragraph.rows[1].x0
    paragraph.left_indent = body_left - left
    paragraph.first_line_indent = first.x0 - body_left
    if _is_justified(paragraph, right, prefer_justify):
        paragraph.alignment = "justify"
    elif all(_is_centered(r, left, right) for r in paragraph.rows):
        paragraph.alignment = "center"
        paragraph.left_indent = paragraph.first_line_indent = 0.0


def _is_justified(paragraph: Paragraph, right: float, prefer_justify: bool) -> bool:
    """Every wrapped line ends at the right edge. A single wrapped line is weak
    evidence on its own, so it defers to the page's prevailing style."""
    wrapped = paragraph.rows[:-1]
    if not wrapped:
        return False
    edge = max(r.x1 for r in wrapped)
    if edge < right - _EDGE_TOLERANCE or any(edge - r.x1 > _JUSTIFY_TOLERANCE for r in wrapped):
        return False
    return len(wrapped) >= 2 or prefer_justify


def _is_centered(row: Row, left: float, right: float) -> bool:
    center = (row.x0 + row.x1) / 2
    return row.x0 - left > _EDGE_TOLERANCE and abs(center - (left + right) / 2) <= _CENTER_TOLERANCE


def _tab_stop(segment: Segment, left: float, right: float, right_edges: list[float]) -> TabStop:
    for edge in right_edges:
        if abs(segment.x1 - edge) <= _SHARED_EDGE_TOLERANCE:
            return TabStop(edge - left, "right")
    if abs(segment.x1 - right) <= _EDGE_TOLERANCE:
        return TabStop(right - left, "right")
    center = (segment.x0 + segment.x1) / 2
    if abs(center - (left + right) / 2) <= _CENTER_TOLERANCE:
        return TabStop((right - left) / 2, "center")
    return TabStop(segment.x0 - left, "left")


def _table_block(table: TableBox) -> TableBlock:
    cells = {(cell.row, cell.col): _cell_paragraphs(cell) for cell in table.cells}
    return TableBlock(table=table, cells=cells)


def _cell_paragraphs(cell: TableCell) -> list[Paragraph]:
    left, right = cell.x0 + CELL_PADDING, cell.x1 - CELL_PADDING
    paragraphs = build_paragraphs(build_rows(cell.spans), left, right)
    assign_spacing(paragraphs, cell.y0)
    return paragraphs
