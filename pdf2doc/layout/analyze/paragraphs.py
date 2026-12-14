"""Merge wrapped rows into paragraphs and work out their alignment, indents,
tab stops, and line spacing."""

from __future__ import annotations

from itertools import pairwise

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.model import DEFAULT_PITCH, Paragraph, Row, Segment, TabStop


def build_paragraphs(
    rows: list[Row], left: float, right: float, config: LayoutConfig
) -> list[Paragraph]:
    """Merge wrapped rows into paragraphs and format them for the text area
    between left and right."""
    paragraphs: list[Paragraph] = []
    for row in rows:
        if paragraphs and continues(paragraphs[-1], row, right, config):
            paragraphs[-1].rows.append(row)
        else:
            paragraphs.append(Paragraph(rows=[row], is_bullet=row.bullet is not None))
    right_edges = _shared_right_edges(rows, config)
    prefer_justify = _prefers_justify(paragraphs, right, config)
    for paragraph in paragraphs:
        _format(paragraph, left, right, right_edges, prefer_justify, config)
    for paragraph, following in pairwise(paragraphs):
        _single_line_pitch(paragraph, following, config)
    return paragraphs


def _single_line_pitch(paragraph: Paragraph, following: Paragraph, config: LayoutConfig) -> None:
    """A one-line paragraph has no line spacing of its own to measure. When a
    paragraph of the same size follows closer than the default spacing, as in
    a list of one-line items, that distance is its line spacing."""
    if len(paragraph.rows) != 1 or abs(following.size - paragraph.size) > config.size_tolerance:
        return
    pitch = following.first_baseline - paragraph.last_baseline
    if 0 < pitch < paragraph.line_pitch:
        paragraph.line_pitch = pitch


def continues(
    paragraph: Paragraph,
    row: Row,
    right: float,
    config: LayoutConfig,
    *,
    check_pitch: bool = True,
) -> bool:
    """Whether row is the next wrapped line of paragraph."""
    last = paragraph.rows[-1]
    if row.bullet is not None or len(row.segments) > 1 or len(last.segments) > 1:
        return False
    if abs(row.size - last.size) > config.size_tolerance:
        return False

    if check_pitch:
        pitch = row.baseline - last.baseline
        if pitch <= 0 or pitch > config.max_line_pitch * last.size:
            return False
        if len(paragraph.rows) >= 2:
            if abs(pitch - line_pitch(paragraph.rows)) > config.pitch_tolerance * last.size:
                return False

    if paragraph.is_bullet or len(paragraph.rows) >= 2:
        body_left = paragraph.rows[1].x0 if len(paragraph.rows) >= 2 else last.x0
        if abs(row.x0 - body_left) > config.indent_tolerance:
            return False
    elif abs(row.x0 - last.x0) > config.max_first_line_indent * last.size:
        return False

    return _wrapped(last, row, right, config)


def line_pitch(rows: list[Row]) -> float:
    """The average distance between consecutive baselines, so the paragraph
    is as tall as in the PDF even where scanned lines sit unevenly."""
    return (rows[-1].baseline - rows[0].baseline) / (len(rows) - 1)


def _wrapped(previous: Row, row: Row, right: float, config: LayoutConfig) -> bool:
    """True if the first word of row would not have fit at the end of previous."""
    text = row.text
    words = text.split()
    if not words:
        return False
    letters = len(text) - text.count(" ")
    word_width = (row.x1 - row.x0) * len(words[0]) / max(letters, 1)
    return previous.x1 + config.word_gap * previous.size + word_width > right - 1.0


def _prefers_justify(paragraphs: list[Paragraph], right: float, config: LayoutConfig) -> bool:
    """Whether the page's wrapped lines run to the right edge (justified) more
    often than they stop clearly short of it (ragged right)."""
    justified = ragged = 0
    for paragraph in paragraphs:
        wrapped = paragraph.rows[:-1]
        if any(right - row.x1 > config.ragged_gap * row.size for row in wrapped):
            ragged += 1
        elif len(wrapped) >= 2 and all(right - row.x1 <= config.edge_tolerance for row in wrapped):
            justified += 1
    return justified > ragged


def _shared_right_edges(rows: list[Row], config: LayoutConfig) -> list[float]:
    """Right edges that the last segment of several rows ends on: text that
    is right-aligned to that edge, even when it is not the page margin."""
    ends = sorted(row.segments[-1].x1 for row in rows if len(row.segments) > 1)
    clusters: list[list[float]] = []
    for end in ends:
        if clusters and end - clusters[-1][-1] <= config.shared_edge_tolerance:
            clusters[-1].append(end)
        else:
            clusters.append([end])
    return [max(cluster) for cluster in clusters if len(cluster) >= 2]


def _format(
    paragraph: Paragraph,
    left: float,
    right: float,
    right_edges: list[float],
    prefer_justify: bool,
    config: LayoutConfig,
) -> None:
    first = paragraph.rows[0]
    many = len(paragraph.rows) >= 2
    paragraph.line_pitch = line_pitch(paragraph.rows) if many else DEFAULT_PITCH * first.size
    paragraph.tab_stops = [
        _tab_stop(seg, left, right, right_edges, config) for seg in first.segments[1:]
    ]

    if paragraph.is_bullet:
        paragraph.left_indent = first.x0 - left
        paragraph.first_line_indent = first.bullet.x0 - first.x0
        justified = _is_justified(paragraph, right, prefer_justify, config)
        paragraph.alignment = "justify" if justified else "left"
        return

    if paragraph.tab_stops:
        paragraph.left_indent = first.segments[0].x0 - left
        return

    width = right - left
    if not many:
        center = (first.x0 + first.x1) / 2
        centered = abs(center - (left + right) / 2) <= config.center_tolerance
        if first.x0 - left > config.min_center_offset * width and centered:
            paragraph.alignment = "center"
        elif (
            abs(first.x1 - right) <= config.edge_tolerance
            and first.x0 - left > config.min_right_offset * width
        ):
            paragraph.alignment = "right"
        else:
            paragraph.left_indent = first.x0 - left
        return

    body_left = paragraph.rows[1].x0
    paragraph.left_indent = body_left - left
    paragraph.first_line_indent = first.x0 - body_left
    if _is_justified(paragraph, right, prefer_justify, config):
        paragraph.alignment = "justify"
    elif all(_is_centered(r, left, right, config) for r in paragraph.rows):
        paragraph.alignment = "center"
        paragraph.left_indent = paragraph.first_line_indent = 0.0


def _is_justified(
    paragraph: Paragraph, right: float, prefer_justify: bool, config: LayoutConfig
) -> bool:
    """Every wrapped line ends at the right edge. A single wrapped line is weak
    evidence on its own, so it defers to the page's prevailing style."""
    wrapped = paragraph.rows[:-1]
    if not wrapped:
        return False
    edge = max(r.x1 for r in wrapped)
    if edge < right - config.edge_tolerance:
        return False
    if any(edge - r.x1 > config.justify_tolerance for r in wrapped):
        return False
    return len(wrapped) >= 2 or prefer_justify


def _is_centered(row: Row, left: float, right: float, config: LayoutConfig) -> bool:
    center = (row.x0 + row.x1) / 2
    return (
        row.x0 - left > config.edge_tolerance
        and abs(center - (left + right) / 2) <= config.center_tolerance
    )


def _tab_stop(
    segment: Segment, left: float, right: float, right_edges: list[float], config: LayoutConfig
) -> TabStop:
    for edge in right_edges:
        if abs(segment.x1 - edge) <= config.shared_edge_tolerance:
            return TabStop(edge - left, "right")
    if abs(segment.x1 - right) <= config.edge_tolerance:
        return TabStop(right - left, "right")
    center = (segment.x0 + segment.x1) / 2
    if abs(center - (left + right) / 2) <= config.center_tolerance:
        return TabStop((right - left) / 2, "center")
    return TabStop(segment.x0 - left, "left")
