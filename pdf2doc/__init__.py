"""pdf2doc - convert PDF files to Word (.docx) documents."""

from pdf2doc.engine import ConversionError, ConversionResult, convert

__version__ = "0.1.0"

__all__ = ["convert", "ConversionError", "ConversionResult", "__version__"]
