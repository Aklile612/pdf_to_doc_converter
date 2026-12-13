"""The interface every conversion engine implements."""

from __future__ import annotations

from typing import Protocol

import pymupdf


class Engine(Protocol):
    name: str
    """Identifier used to select the engine, e.g. on the command line."""
    description: str
    """One-line summary shown in the CLI help."""

    def convert(
        self, document: pymupdf.Document, input_path: str, output_path: str, pages: range
    ) -> int:
        """Write the given pages of document (opened from input_path) to
        output_path as .docx and return how many pages were converted.

        Raise pdf2doc.errors.ConversionError for problems the user can act on.
        """
        ...
