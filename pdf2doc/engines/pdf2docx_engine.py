"""Engine backed by the pdf2docx library, an optional install."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager

import pymupdf

from pdf2doc.errors import ConversionError

INSTALL_HINT = "pip install 'pdf2doc[pdf2docx]'"


class Pdf2DocxEngine:
    name = "pdf2docx"
    description = f"uses the pdf2docx library (install with: {INSTALL_HINT})"

    def convert(
        self, document: pymupdf.Document, input_path: str, output_path: str, pages: range
    ) -> int:
        try:
            from pdf2docx import Converter
        except ImportError as exc:
            raise ConversionError(
                f"The 'pdf2docx' engine needs the optional pdf2docx package. "
                f"Install it with: {INSTALL_HINT}"
            ) from exc

        converter = Converter(input_path)
        try:
            with _quiet_logging():
                converter.convert(output_path, start=pages.start, end=pages.stop)
            return sum(1 for page in converter.pages if page.finalized)
        finally:
            converter.close()


@contextmanager
def _quiet_logging() -> Iterator[None]:
    """Suppress pdf2docx's per-page INFO logging, which goes to the root logger."""
    root = logging.getLogger()
    previous = root.level
    root.setLevel(logging.WARNING)
    try:
        yield
    finally:
        root.setLevel(previous)
