from __future__ import annotations

import os
import sys

import pytest
from docx import Document

from pdf2doc.api import ConversionError, ConversionResult, convert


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

    with pytest.raises(ConversionError, match=r"pip install 'pdf2doc\[pdf2docx\]'"):
        convert(valid_pdf, str(tmp_path / "out.docx"), engine="pdf2docx")
