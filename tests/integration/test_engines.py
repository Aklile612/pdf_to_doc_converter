from __future__ import annotations

import pytest
from docx import Document

from pdf2doc import engines
from pdf2doc.api import ConversionError, convert
from pdf2doc.cli import main


class _FakeEngine:
    name = "fake"
    description = "writes an empty document"

    def __init__(self) -> None:
        self.pages: range | None = None

    def convert(self, document, input_path, output_path, pages):
        self.pages = pages
        Document().save(output_path)
        return len(pages)


@pytest.fixture
def fake_engine(monkeypatch):
    engine = _FakeEngine()
    monkeypatch.setitem(engines._REGISTRY, engine.name, engine)
    return engine


def test_builtin_engines_are_registered_with_layout_as_default():
    assert engines.engine_names()[:2] == ["layout", "pdf2docx"]
    assert engines.DEFAULT_ENGINE == "layout"


def test_get_engine_unknown_name_lists_choices():
    with pytest.raises(ConversionError, match="Choose one of: layout, pdf2docx"):
        engines.get_engine("magic")


def test_register_rejects_duplicate_name():
    with pytest.raises(ValueError, match="already registered"):
        engines.register(engines.get_engine("layout"))


def test_registered_engine_is_used_by_convert_with_page_range(
    fake_engine, multi_page_pdf, tmp_path
):
    result = convert(multi_page_pdf, str(tmp_path / "out.docx"), start=1, engine="fake")

    assert fake_engine.pages == range(1, 3)
    assert result.pages_converted == 2


def test_registered_engine_is_selectable_from_cli(fake_engine, valid_pdf, tmp_path):
    exit_code = main([valid_pdf, "-o", str(tmp_path / "out.docx"), "--engine", "fake"])

    assert exit_code == 0
    assert fake_engine.pages == range(0, 1)
