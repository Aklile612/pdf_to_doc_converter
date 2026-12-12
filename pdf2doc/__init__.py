"""pdf2doc - a simple, open-source PDF to Word (.docx) converter.

This package exposes the public API used by both the command-line
interface and other Python programs:

    from pdf2doc import convert, ConversionError, ConversionResult

The conversion logic is implemented in :mod:`pdf2doc.engine` (issue #3).
This module only defines the package version and re-exports the public
names so callers have a stable import path.
"""

from pdf2doc.engine import ConversionError, ConversionResult, convert

__version__ = "0.1.0"

__all__ = ["convert", "ConversionError", "ConversionResult", "__version__"]
