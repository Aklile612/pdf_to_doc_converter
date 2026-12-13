"""Horizontal rules, underlines, and the straight strokes that outline tables."""

from __future__ import annotations

from pdf2doc.layout.config import LayoutConfig
from pdf2doc.layout.geometry import overlap
from pdf2doc.layout.model import Rule, Span

Edge = tuple[float, float, float]
"""A straight stroke as (position, start, end)."""


def find_rules(drawings: list[dict], config: LayoutConfig) -> list[Rule]:
    """Thin horizontal lines drawn on the page."""
    rules = []
    for drawing in drawings:
        rect = drawing["rect"]
        if rect.width < config.min_rule_length or rect.height > config.max_rule_thickness:
            continue
        stroke = drawing.get("width") or 0.0
        thickness = max(rect.height, stroke, 0.25)
        rgb = drawing.get("color") or drawing.get("fill")
        rules.append(Rule(rect.x0, rect.x1, (rect.y0 + rect.y1) / 2, thickness, _hex_rgb(rgb)))
    return rules


def find_edges(drawings: list[dict], config: LayoutConfig) -> tuple[list[Edge], list[Edge]]:
    """Every straight vertical and horizontal stroke on the page, used to find
    a table's true outer border."""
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
                if rect.width <= config.max_edge_thickness:
                    vertical.append(((rect.x0 + rect.x1) / 2, rect.y0, rect.y1))
                elif rect.height <= config.max_edge_thickness:
                    horizontal.append(((rect.y0 + rect.y1) / 2, rect.x0, rect.x1))
                elif stroked:
                    vertical += [(rect.x0, rect.y0, rect.y1), (rect.x1, rect.y0, rect.y1)]
                    horizontal += [(rect.y0, rect.x0, rect.x1), (rect.y1, rect.x0, rect.x1)]
    return vertical, horizontal


def apply_underlines(spans: list[Span], rules: list[Rule]) -> list[Rule]:
    """Mark spans that have a rule drawn just under them as underlined, and
    return the rules that are not underlines."""
    remaining = []
    for rule in rules:
        hits = [
            s
            for s in spans
            if s.baseline - 1.0 <= rule.y <= s.y1 + 0.3 * s.size
            and overlap(s.x0, s.x1, rule.x0, rule.x1) >= 0.5 * (s.x1 - s.x0)
        ]
        covered = sum(s.x1 - s.x0 for s in hits)
        if hits and rule.x1 - rule.x0 <= covered + 0.5 * max(s.size for s in hits):
            for span in hits:
                span.underline = True
        else:
            remaining.append(rule)
    return remaining


def _hex_rgb(rgb: tuple[float, ...] | None) -> str | None:
    if not rgb or len(rgb) < 3:
        return None
    r, g, b = (round(max(0.0, min(1.0, c)) * 255) for c in rgb[:3])
    return None if (r, g, b) == (0, 0, 0) else f"{r:02X}{g:02X}{b:02X}"
