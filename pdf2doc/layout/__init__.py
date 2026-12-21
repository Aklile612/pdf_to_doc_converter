"""Layout reconstruction engine: PDF pages to an editable .docx that keeps
the source layout. See docs/ARCHITECTURE.md for how the steps fit together."""

from pdf2doc.layout.config import DEFAULT_CONFIG, LayoutConfig
from pdf2doc.layout.extract import OcrMode, check_language
from pdf2doc.layout.model import PageCounts
from pdf2doc.layout.pipeline import build_docx

__all__ = [
    "DEFAULT_CONFIG",
    "LayoutConfig",
    "OcrMode",
    "PageCounts",
    "build_docx",
    "check_language",
]
