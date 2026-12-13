"""Conversion engines and the registry that selects them by name.

To add an engine, implement the Engine protocol in a new module and register
an instance of it below.
"""

from __future__ import annotations

from pdf2doc.engines.base import ConversionJob, Engine
from pdf2doc.engines.layout_engine import LayoutEngine
from pdf2doc.engines.pdf2docx_engine import Pdf2DocxEngine
from pdf2doc.errors import ConversionError

__all__ = ["DEFAULT_ENGINE", "ConversionJob", "Engine", "engine_names", "get_engine", "register"]

DEFAULT_ENGINE = "layout"

_REGISTRY: dict[str, Engine] = {}


def register(engine: Engine) -> None:
    """Make engine selectable by its name."""
    if engine.name in _REGISTRY:
        raise ValueError(f"An engine named '{engine.name}' is already registered.")
    _REGISTRY[engine.name] = engine


def get_engine(name: str) -> Engine:
    try:
        return _REGISTRY[name]
    except KeyError:
        choices = ", ".join(engine_names())
        raise ConversionError(f"Unknown engine '{name}'. Choose one of: {choices}.") from None


def engine_names() -> list[str]:
    return list(_REGISTRY)


register(LayoutEngine())
register(Pdf2DocxEngine())
