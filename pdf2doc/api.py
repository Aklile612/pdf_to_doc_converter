"""The public conversion API: open and check the PDF, then run an engine."""

from __future__ import annotations

from dataclasses import dataclass

import pymupdf

from pdf2doc.engines import DEFAULT_ENGINE, get_engine
from pdf2doc.errors import ConversionError
from pdf2doc.validation import default_output_path

__all__ = ["ConversionError", "ConversionResult", "convert"]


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
    engine: str = DEFAULT_ENGINE,
) -> ConversionResult:
    """Convert a PDF file to a Word (.docx) document.

    output_path defaults to input_path with its extension replaced by
    .docx. start/end select a 0-based, half-open page range (end is
    exclusive); omit both to convert every page. engine names a registered
    engine (see pdf2doc.engines).

    Raises ConversionError if the PDF is missing, invalid, corrupt,
    password-protected, the page range is out of bounds, or the engine is
    unknown or unavailable.
    """
    selected = get_engine(engine)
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
        pages = range(start or 0, total_pages if end is None else end)
        pages_converted = selected.convert(document, input_path, output_path, pages)
    except ConversionError:
        raise
    except Exception as exc:
        raise ConversionError(
            f"Failed to convert '{input_path}' to '{output_path}': {exc}"
        ) from exc
    finally:
        document.close()

    return ConversionResult(output_path=output_path, pages_converted=pages_converted)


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
