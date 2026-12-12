"""Shared helpers for input validation and path handling."""

from __future__ import annotations

import os
from typing import Optional


class ValidationError(Exception):
    """Raised when user-supplied input or output paths are not usable."""


def validate_input_path(input_path: str) -> str:
    """Check that input_path exists, is a file, and ends in .pdf.

    Returns input_path unchanged. Raises ValidationError with a clear,
    user-facing message otherwise.
    """
    if not os.path.exists(input_path):
        raise ValidationError(f"Input file not found: '{input_path}'")

    if not os.path.isfile(input_path):
        raise ValidationError(f"Input path is not a file: '{input_path}'")

    if os.path.splitext(input_path)[1].lower() != ".pdf":
        raise ValidationError(f"Input file is not a PDF (expected a .pdf file): '{input_path}'")

    return input_path


def default_output_path(input_path: str) -> str:
    """Derive the default .docx path for a PDF: same location and base
    name, with the extension replaced by .docx."""
    root, _ext = os.path.splitext(input_path)
    return f"{root}.docx"


def resolve_output_path(input_path: str, output_path: Optional[str]) -> str:
    """Return output_path if given, otherwise the default derived from
    input_path."""
    return output_path if output_path is not None else default_output_path(input_path)


def check_overwrite(output_path: str, force: bool) -> None:
    """Raise ValidationError if output_path already exists and force is
    False."""
    if os.path.exists(output_path) and not force:
        raise ValidationError(
            f"Output file already exists: '{output_path}'. Use --force to overwrite it."
        )
