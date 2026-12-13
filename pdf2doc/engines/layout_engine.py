"""The default engine: pdf2doc's own layout reconstruction."""

from __future__ import annotations

import pymupdf

from pdf2doc.layout import DEFAULT_CONFIG, LayoutConfig, build_docx


class LayoutEngine:
    name = "layout"
    description = "rebuilds the page layout as editable Word paragraphs (default)"

    def __init__(self, config: LayoutConfig = DEFAULT_CONFIG) -> None:
        self.config = config

    def convert(
        self, document: pymupdf.Document, input_path: str, output_path: str, pages: range
    ) -> int:
        return build_docx(document, pages, output_path, self.config)
