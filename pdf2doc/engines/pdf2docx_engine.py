"""Engine backed by the pdf2docx library, an optional install."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from pdf2doc.engines.base import ConversionJob
from pdf2doc.errors import ConversionError
from pdf2doc.layout import PageCounts

INSTALL_HINT = "pip install 'pdf2doc-layout[pdf2docx]'"


class Pdf2DocxEngine:
    name = "pdf2docx"
    description = f"uses the pdf2docx library (install with: {INSTALL_HINT})"

    def convert(self, job: ConversionJob) -> PageCounts:
        try:
            from pdf2docx import Converter
        except ImportError as exc:
            raise ConversionError(
                f"The 'pdf2docx' engine needs the optional pdf2docx package. "
                f"Install it with: {INSTALL_HINT}"
            ) from exc

        if isinstance(job.source, str):
            converter = Converter(job.source, password=job.password)
        else:
            converter = Converter(stream=job.source, password=job.password)
        try:
            with _quiet_logging():
                # pdf2docx's own multi_processing only works for a continuous
                # start/end range, not the page list we always pass, so this
                # engine ignores job.workers and converts in one process.
                converter.convert(job.output, pages=list(job.pages))
            return PageCounts(sum(1 for page in converter.pages if page.finalized))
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
