"""PDF to DOCX conversion: validates the input and runs the selected engine."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pymupdf

from pdf2doc.layout import build_docx
from pdf2doc.utils import default_output_path

ENGINES = ("layout", "pdf2docx")


class ConversionError(Exception):
    """Raised when a PDF cannot be converted to a Word document."""


@dataclass(frozen=True)
class ConversionResult:
    """Result of a successful conversion."""

    output_path: str
    pages_converted: int


def convert(
    input_path: str,
    output_path: str | None = None,
    *,
    start: int | None = None,
    end: int | None = None,
    engine: str = "layout",
) -> ConversionResult:
    """Convert a PDF file to a Word (.docx) document.

    output_path defaults to input_path with its extension replaced by
    .docx. start/end select a 0-based, half-open page range (end is
    exclusive); omit both to convert every page. engine is "layout" (pdf2doc's
    own layout reconstruction, the default) or "pdf2docx".

    Raises ConversionError if the PDF is missing, invalid, corrupt,
    password-protected, the page range is out of bounds, or the engine is
    unknown.
    """
    if engine not in ENGINES:
        raise ConversionError(f"Unknown engine '{engine}'. Choose one of: {', '.join(ENGINES)}.")
    if output_path is None:
        output_path = default_output_path(input_path)

    try:
        document = pymupdf.open(input_path)
    except Exception as exc:
        raise ConversionError(f"Could not open '{input_path}' as a PDF: {exc}") from exc

    try:
        if not document.is_pdf:
            raise ConversionError(f"'{input_path}' is not a PDF document.")
        if document.needs_pass:
            raise ConversionError(
                f"'{input_path}' is password-protected. "
                "Password-protected PDFs are not supported yet."
            )

        total_pages = document.page_count
        _validate_page_range(start, end, total_pages)
        first = start if start is not None else 0
        last = end if end is not None else total_pages

        if engine == "layout":
            pages_converted = build_docx(document, range(first, last), output_path)
        else:
            pages_converted = _convert_with_pdf2docx(input_path, output_path, first, end)
    except ConversionError:
        raise
    except Exception as exc:
        raise ConversionError(
            f"Failed to convert '{input_path}' to '{output_path}': {exc}"
        ) from exc
    finally:
        document.close()

    return ConversionResult(output_path=output_path, pages_converted=pages_converted)


def _convert_with_pdf2docx(input_path: str, output_path: str, start: int, end: int | None) -> int:
    from pdf2docx import Converter

    converter = Converter(input_path)
    try:
        with _quiet_pdf2docx_logging():
            converter.convert(output_path, start=start, end=end)
        return sum(1 for page in converter.pages if page.finalized)
    finally:
        converter.close()


def _validate_page_range(start: int | None, end: int | None, total_pages: int) -> None:
    if start is not None and start < 0:
        raise ConversionError(f"start page {start} must be 0 or greater.")

    if start is not None and start >= total_pages:
        raise ConversionError(
            f"start page {start} is out of range for this {total_pages}-page document."
        )

    if end is not None and end > total_pages:
        raise ConversionError(
            f"end page {end} exceeds this document's length ({total_pages} pages)."
        )

    effective_start = start if start is not None else 0
    if end is not None and end <= effective_start:
        raise ConversionError(f"start page {effective_start} must be before end page {end}.")


class _quiet_pdf2docx_logging:
    """Suppresses pdf2docx's per-page INFO logging for one conversion call."""

    def __enter__(self) -> None:
        self._root_logger = logging.getLogger()
        self._previous_level = self._root_logger.level
        self._root_logger.setLevel(logging.WARNING)

    def __exit__(self, *exc_info: object) -> None:
        self._root_logger.setLevel(self._previous_level)
