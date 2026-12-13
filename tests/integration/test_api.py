from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest
from docx import Document

from pdf2doc.api import ConversionError, ConversionResult, convert
from pdf2doc.layout import LayoutConfig
from tests.pdfs import LEFT, RIGHT, SIZE, build_pdf, text_width


def test_convert_valid_pdf_with_default_output_path(valid_pdf):
    result = convert(valid_pdf)

    assert isinstance(result, ConversionResult)
    assert result.output_path == os.path.splitext(valid_pdf)[0] + ".docx"
    assert result.pages_converted == 1

    text = "\n".join(p.text for p in Document(result.output_path).paragraphs)
    assert "Hello pdf2doc test document." in text


def test_convert_valid_pdf_with_explicit_output_path(valid_pdf, tmp_path):
    output_path = str(tmp_path / "custom_name.docx")

    result = convert(valid_pdf, output_path)

    assert result.output_path == output_path
    assert os.path.exists(output_path)


def test_convert_page_range_converts_only_requested_pages(multi_page_pdf, tmp_path):
    output_path = str(tmp_path / "range.docx")

    result = convert(multi_page_pdf, output_path, start=0, end=2)

    assert result.pages_converted == 2
    text = "\n".join(p.text for p in Document(output_path).paragraphs)
    assert "Page 1 content" in text
    assert "Page 2 content" in text
    assert "Page 3 content" not in text


def test_convert_missing_file_raises_conversion_error(tmp_path):
    missing = str(tmp_path / "does_not_exist.pdf")

    with pytest.raises(ConversionError):
        convert(missing)


def test_convert_corrupt_pdf_raises_conversion_error(corrupt_pdf):
    with pytest.raises(ConversionError):
        convert(corrupt_pdf)


def test_convert_password_protected_pdf_raises_conversion_error(encrypted_pdf):
    with pytest.raises(ConversionError, match="password-protected"):
        convert(encrypted_pdf)


def test_convert_out_of_range_start_raises_conversion_error(multi_page_pdf, tmp_path):
    output_path = str(tmp_path / "bad.docx")

    with pytest.raises(ConversionError, match="out of range"):
        convert(multi_page_pdf, output_path, start=10)


def test_convert_start_after_end_raises_conversion_error(multi_page_pdf, tmp_path):
    output_path = str(tmp_path / "bad.docx")

    with pytest.raises(ConversionError, match="before end page"):
        convert(multi_page_pdf, output_path, start=2, end=1)


def test_convert_with_pdf2docx_engine(valid_pdf, tmp_path):
    pytest.importorskip("pdf2docx")
    output_path = str(tmp_path / "pdf2docx.docx")

    result = convert(valid_pdf, output_path, engine="pdf2docx")

    assert result.pages_converted == 1
    text = "\n".join(p.text for p in Document(output_path).paragraphs)
    assert "Hello pdf2doc test document." in text


def test_convert_unknown_engine_raises_conversion_error(valid_pdf):
    with pytest.raises(ConversionError, match="Unknown engine"):
        convert(valid_pdf, engine="magic")


def test_convert_pdf2docx_engine_without_package_explains_how_to_install(
    valid_pdf, tmp_path, monkeypatch
):
    monkeypatch.setitem(sys.modules, "pdf2docx", None)

    with pytest.raises(ConversionError, match=r"pip install 'pdf2doc-layout\[pdf2docx\]'"):
        convert(valid_pdf, str(tmp_path / "out.docx"), engine="pdf2docx")


def _text(docx) -> str:
    return "\n".join(p.text for p in Document(docx).paragraphs)


def test_convert_encrypted_pdf_with_password(encrypted_pdf, tmp_path):
    output = tmp_path / "out.docx"

    result = convert(encrypted_pdf, output, password="secret123")

    assert result.pages_converted == 1
    assert "secret" in _text(output)


def test_convert_encrypted_pdf_with_wrong_password_raises(encrypted_pdf, tmp_path):
    with pytest.raises(ConversionError, match="Wrong password"):
        convert(encrypted_pdf, tmp_path / "out.docx", password="nope")


def test_convert_pdf_bytes_to_stream(valid_pdf):
    output = io.BytesIO()

    result = convert(Path(valid_pdf).read_bytes(), output)

    assert result.output_path is None
    assert result.pages_converted == 1
    assert "Hello pdf2doc test document." in _text(io.BytesIO(output.getvalue()))


def test_convert_reads_a_binary_stream(valid_pdf, tmp_path):
    output = tmp_path / "out.docx"

    with open(valid_pdf, "rb") as stream:
        convert(stream, output)

    assert "Hello pdf2doc test document." in _text(output)


def test_convert_accepts_path_objects(valid_pdf, tmp_path):
    result = convert(Path(valid_pdf), tmp_path / "out.docx")

    assert result.output_path == str(tmp_path / "out.docx")


def test_convert_bytes_without_target_raises_value_error(valid_pdf):
    with pytest.raises(ValueError, match="target is required"):
        convert(Path(valid_pdf).read_bytes())


@pytest.mark.parametrize("source", [123, io.StringIO("not bytes")])
def test_convert_rejects_invalid_source_types(source, tmp_path):
    with pytest.raises(TypeError, match="source must be"):
        convert(source, tmp_path / "out.docx")


def test_convert_selected_pages(multi_page_pdf, tmp_path):
    output = tmp_path / "out.docx"

    result = convert(multi_page_pdf, output, pages=[2, 0, 2])

    assert result.pages_converted == 2
    text = _text(output)
    assert "Page 1 content" in text
    assert "Page 2 content" not in text
    assert "Page 3 content" in text


def test_convert_pages_with_start_raises_value_error(multi_page_pdf, tmp_path):
    with pytest.raises(ValueError, match="either pages or start/end"):
        convert(multi_page_pdf, tmp_path / "out.docx", pages=[0], start=1)


@pytest.mark.parametrize(("pages", "message"), [([5], "out of range"), ([], "pages is empty")])
def test_convert_invalid_pages_raise_conversion_error(multi_page_pdf, tmp_path, pages, message):
    with pytest.raises(ConversionError, match=message):
        convert(multi_page_pdf, tmp_path / "out.docx", pages=pages)


def test_convert_passes_layout_config_to_the_layout_engine(tmp_path):
    def draw(page, _):
        page.insert_text((LEFT, 100), "Engineer", fontsize=SIZE)
        page.insert_text((RIGHT - text_width("2020"), 100), "2020", fontsize=SIZE)

    pdf = build_pdf(tmp_path, draw)
    default, merged = tmp_path / "default.docx", tmp_path / "merged.docx"

    convert(pdf, default)
    convert(pdf, merged, config=LayoutConfig(segment_gap=100.0))

    assert "Engineer\t2020" in _text(default)
    assert "Engineer 2020" in _text(merged)


def test_pdf2docx_engine_with_bytes_pages_and_password(encrypted_pdf, tmp_path):
    pytest.importorskip("pdf2docx")
    output = tmp_path / "out.docx"

    result = convert(
        Path(encrypted_pdf).read_bytes(),
        output,
        pages=[0],
        password="secret123",
        engine="pdf2docx",
    )

    assert result.pages_converted == 1
    assert "secret" in _text(output)
