"""Core conversion engine.

NOTE: This is the packaging skeleton created in issue #1. The real
PDF-to-DOCX conversion is implemented in issue #3; until then
:func:`convert` raises :class:`NotImplementedError` so the public API
exists and the package imports cleanly.
"""

from __future__ import annotations

from typing import Optional


class ConversionError(Exception):
    """Raised when a PDF cannot be converted to a Word document.

    Examples: the file is corrupt, encrypted/password-protected, or not a
    valid PDF. Carries a human-readable message suitable for showing to the
    user.
    """


def convert(
    input_path: str,
    output_path: Optional[str] = None,
    *,
    start: Optional[int] = None,
    end: Optional[int] = None,
) -> str:
    """Convert a PDF file to a Word (.docx) document.

    Parameters
    ----------
    input_path:
        Path to the source PDF file.
    output_path:
        Where to write the ``.docx``. If ``None``, a default derived from
        ``input_path`` is used (implemented in issue #3).
    start, end:
        Optional 0-based inclusive page range to convert.

    Returns
    -------
    str
        The path to the written ``.docx`` file.

    Raises
    ------
    ConversionError
        If the PDF cannot be read or converted.
    """
    raise NotImplementedError(
        "Conversion is implemented in issue #3; this is the issue #1 skeleton."
    )
