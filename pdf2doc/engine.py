"""PDF to DOCX conversion engine, backed by the pdf2docx package."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Optional

from pdf2docx import Converter


class ConversionError(Exception):
    """Raised when a PDF cannot be converted to a Word document."""


@dataclass(frozen=True)
class ConversionResult:
    """Result of a successful conversion."""

    output_path: str
    pages_converted: int


def convert(
    input_path: str,
    output_path: Optional[str] = None,
    *,
    start: Optional[int] = None,
    end: Optional[int] = None,
) -> ConversionResult:
    """Convert a PDF file to a Word (.docx) document.

    output_path defaults to input_path with its extension replaced by
    .docx. start/end select a 0-based, half-open page range (end is
    exclusive); omit both to convert every page.

    Raises ConversionError if the PDF is missing, invalid, corrupt,
    password-protected, or the page range is out of bounds.
    """
    if output_path is None:
        output_path = _default_output_path(input_path)

    try:
        converter = Converter(input_path)
    except Exception as exc:
        raise ConversionError(f"Could not open '{input_path}' as a PDF: {exc}") from exc

    try:
        if converter.fitz_doc.needs_pass:
            raise ConversionError(
                f"'{input_path}' is password-protected. "
                "Password-protected PDFs are not supported yet."
            )

        total_pages = converter.fitz_doc.page_count
        _validate_page_range(start, end, total_pages)

        effective_start = start if start is not None else 0
        with _quiet_pdf2docx_logging():
            converter.convert(output_path, start=effective_start, end=end)

        pages_converted = sum(1 for page in converter.pages if page.finalized)
    except ConversionError:
        raise
    except Exception as exc:
        raise ConversionError(
            f"Failed to convert '{input_path}' to '{output_path}': {exc}"
        ) from exc
    finally:
        converter.close()

    return ConversionResult(output_path=output_path, pages_converted=pages_converted)


def _default_output_path(input_path: str) -> str:
    root, _ext = os.path.splitext(input_path)
    return f"{root}.docx"


def _validate_page_range(start: Optional[int], end: Optional[int], total_pages: int) -> None:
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
