"""Tuning thresholds for the layout engine.

Values described as "x font size" are multiplied by the size of the text they
apply to, so they scale with the document. All other distances are in PDF
points (1/72 inch).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LayoutConfig:
    # Extraction
    min_rule_length: float = 10.0
    """Shortest horizontal stroke treated as a rule."""
    max_rule_thickness: float = 2.0
    """Thickest horizontal stroke treated as a rule rather than a filled shape."""
    max_edge_thickness: float = 2.5
    """Thickest filled rectangle treated as a table border line."""
    edge_merge: float = 2.5
    """Table grid lines closer than this are the same line."""
    min_cell_side: float = 3.0
    """Table cells narrower or shorter than this are border slivers, not cells."""
    min_image_side: float = 4.0
    """Images smaller than this on either side are ignored."""
    image_dpi: int = 150
    """Resolution for re-rendering images in formats Word cannot embed."""

    # Lines and segments
    row_baseline_tolerance: float = 0.4
    """Spans whose baselines differ by less than this (x font size) share a line."""
    segment_gap: float = 1.5
    """A horizontal gap wider than this (x font size) splits a line into tab-separated
    segments."""
    word_gap: float = 0.15
    """A gap wider than this (x font size) between two spans is a space."""

    # Paragraphs
    max_line_pitch: float = 1.7
    """Lines further apart than this (x font size) start a new paragraph."""
    pitch_tolerance: float = 0.25
    """Allowed variation (x font size) of line spacing within a paragraph."""
    size_tolerance: float = 0.6
    """Lines whose font sizes differ by more than this belong to different paragraphs."""
    max_first_line_indent: float = 4.0
    """Largest first-line indent (x font size) of a wrapped paragraph."""
    indent_tolerance: float = 2.5
    """Allowed variation of the left edge of a paragraph's wrapped lines."""

    # Alignment
    edge_tolerance: float = 3.0
    """Text ending this close to the right margin ends at the margin."""
    shared_edge_tolerance: float = 1.0
    """Right edges this close together are the same tab stop."""
    justify_tolerance: float = 1.5
    """Allowed variation of the right edge of a justified paragraph's lines."""
    center_tolerance: float = 2.0
    """Text whose centre is this close to the margin centre is centred."""
    ragged_gap: float = 2.0
    """A wrapped line ending further than this (x font size) from the margin marks
    ragged-right text."""
    min_center_offset: float = 0.1
    """A single centred line must start at least this fraction of the text width in."""
    min_right_offset: float = 0.4
    """A single right-aligned line must start at least this fraction of the text width
    in."""

    # Rules
    min_rule_width: float = 0.5
    """Rules narrower than this fraction of the text width are ignored."""
    rule_attach_distance: float = 2.0
    """A rule this close (x font size) below a paragraph becomes its bottom border."""

    # Pagination
    max_bottom_margin: float = 72.0
    """Largest bottom margin taken from the PDF."""

    # OCR
    ocr_language: str = "eng"
    """Tesseract language(s) to recognize, e.g. "eng" or "eng+deu" (see #10)."""
    ocr_dpi: int = 300
    """Resolution at which pages are rendered for OCR; 300 suits most scans."""
    ocr_min_confidence: float = 40.0
    """Recognized words below this Tesseract confidence (0-100) are dropped."""
    ocr_text_char_threshold: int = 8
    """In auto mode, a page with more extractable characters than this is not a scan."""
    ocr_image_coverage: float = 0.5
    """In auto mode, a scan is marked when one image covers at least this fraction of
    the page; such page-sized images are replaced by the recognized text."""


DEFAULT_CONFIG = LayoutConfig()
