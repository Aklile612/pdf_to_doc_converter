"""pdf2doc - a simple, open-source PDF to Word (.docx) converter.

This package exposes the public API used by both the command-line
interface and other Python programs:

    from pdf2doc import convert, ConversionError

The actual conversion logic is implemented in :mod:`pdf2doc.engine`
(tracked in issue #3). This module only defines the package version and
re-exports the public names so callers have a stable import path.
"""

from pdf2doc.engine import ConversionError, convert

__version__ = "0.1.0"

__all__ = ["convert", "ConversionError", "__version__"]
