"""Core conversion engine: PDF -> DOCX, backed by the ``pdf2docx`` package.

Implements the public API declared in the issue #1 skeleton: ``convert()``
and ``ConversionError``. Also introduces ``ConversionResult``, the small
object ``convert()`` returns so callers can see what happened (output
path, pages converted), per issue #3's acceptance criteria.

Scope note: this module translates *runtime* failures (a missing, corrupt,
or password-protected PDF; an out-of-range page request) into one clear
``ConversionError``. Validating the shape of user input ahead of time
(does this path exist, does it end in ``.pdf``, would this overwrite an
existing file) is issue #5's job, in :mod:`pdf2doc.utils`. Wiring this
function up to command-line flags is issue #4.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Optional

from pdf2docx import Converter


class ConversionError(Exception):
    """Raised when a PDF cannot be converted to a Word document.

    Covers cases such as: the file is missing or not a valid PDF, the PDF
    is corrupt, the PDF is password-protected, or the requested page range
    does not exist in the document. Carries a human-readable message
    suitable for showing directly to the user.
    """


@dataclass(frozen=True)
class ConversionResult:
    """What a successful conversion produced.

    Attributes
    ----------
    output_path:
        The path the ``.docx`` file was written to.
    pages_converted:
        How many PDF pages were actually converted. May be less than the
        number requested if pdf2docx had to skip an individual page it
        could not parse; that page-level detail is logged by pdf2docx
        itself and is not treated as a fatal error here.
    """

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

    Parameters
    ----------
    input_path:
        Path to the source PDF file.
    output_path:
        Where to write the ``.docx``. If ``None``, defaults to
        ``input_path`` with its extension replaced by ``.docx`` (e.g.
        ``report.pdf`` -> ``report.docx``). An existing file at this path
        is overwritten; refusing to overwrite without an explicit
        ``--force`` is a CLI-level concern (issue #5), not this
        function's.
    start, end:
        Optional 0-based page range to convert, Python-slice style: page
        numbering starts at 0 and ``end`` is exclusive. For example
        ``start=0, end=2`` converts the first two pages. Omit both to
        convert every page.

    Returns
    -------
    ConversionResult
        The output path written to and how many pages were converted.

    Raises
    ------
    ConversionError
        If the PDF cannot be opened or converted: it is missing, not a
        valid PDF, corrupt, password-protected, or the requested page
        range is invalid for this document.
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
    """Derive a default ``.docx`` path from a PDF path: same location and
    base name, with the extension replaced by ``.docx``."""
    root, _ext = os.path.splitext(input_path)
    return f"{root}.docx"


def _validate_page_range(start: Optional[int], end: Optional[int], total_pages: int) -> None:
    """Raise ``ConversionError`` if ``start``/``end`` is not a sane,
    0-based, Python-slice-style range for a document of ``total_pages``
    pages."""
    if start is not None and start < 0:
        raise ConversionError(f"start page {start} must be 0 or greater.")

    if start is not None and start >= total_pages:
        raise ConversionError(
            f"start page {start} is out of range for this "
            f"{total_pages}-page document."
        )

    if end is not None and end > total_pages:
        raise ConversionError(
            f"end page {end} exceeds this document's length ({total_pages} pages)."
        )

    effective_start = start if start is not None else 0
    if end is not None and end <= effective_start:
        raise ConversionError(
            f"start page {effective_start} must be before end page {end}."
        )


class _quiet_pdf2docx_logging:
    """Context manager that temporarily raises the root logger's level.

    pdf2docx calls ``logging.basicConfig(level=logging.INFO, ...)`` on the
    *root* logger as an import-time side effect, then logs a line for
    every page it processes. That is outside our control and not
    something we want printed by default every time ``convert()`` runs.
    This only raises the level for the duration of one conversion, and
    always restores the caller's previous level afterwards, so importing
    pdf2doc does not permanently change logging behaviour for the rest of
    the process. (Verbose/progress output is a CLI concern, issue #12.)
    """

    def __enter__(self) -> None:
        self._root_logger = logging.getLogger()
        self._previous_level = self._root_logger.level
        self._root_logger.setLevel(logging.WARNING)

    def __exit__(self, *exc_info: object) -> None:
        self._root_logger.setLevel(self._previous_level)
