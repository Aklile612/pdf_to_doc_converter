from __future__ import annotations

import time
import zipfile
from datetime import datetime, timezone

import pymupdf
import pytest
from docx import Document

from pdf2doc.api import convert
from pdf2doc.layout.extract.metadata import parse_pdf_date


def test_same_input_gives_byte_identical_output(valid_pdf, tmp_path, monkeypatch):
    first, second = tmp_path / "first.docx", tmp_path / "second.docx"

    monkeypatch.setattr(time, "time", lambda: 1_700_000_000.0)
    convert(valid_pdf, str(first))
    monkeypatch.setattr(time, "time", lambda: 1_800_000_000.0)
    convert(valid_pdf, str(second))

    assert first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(first) as archive:
        assert {item.date_time for item in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}


def test_document_properties_come_from_pdf_metadata(tmp_path):
    path = tmp_path / "input.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Hello")
    doc.set_metadata(
        {
            "title": "Quarterly Report",
            "author": "Jane Doe",
            "subject": "Finance",
            "keywords": "q3, revenue",
            "creationDate": "D:20240102030405+01'00'",
            "modDate": "D:20240203040506Z",
        }
    )
    doc.save(path)
    doc.close()
    output = tmp_path / "output.docx"

    convert(str(path), str(output))

    properties = Document(str(output)).core_properties
    assert properties.title == "Quarterly Report"
    assert properties.author == "Jane Doe"
    assert properties.subject == "Finance"
    assert properties.keywords == "q3, revenue"
    assert properties.comments == ""
    assert properties.created == datetime(2024, 1, 2, 2, 4, 5, tzinfo=timezone.utc)
    assert properties.modified == datetime(2024, 2, 3, 4, 5, 6, tzinfo=timezone.utc)


def test_document_without_pdf_dates_has_no_template_dates(valid_pdf, tmp_path):
    output = tmp_path / "output.docx"
    pdf = pymupdf.open(valid_pdf)
    pdf.set_metadata({})
    stripped = tmp_path / "stripped.pdf"
    pdf.save(stripped)
    pdf.close()

    convert(str(stripped), str(output))

    properties = Document(str(output)).core_properties
    assert properties.created is None
    assert properties.modified is None
    assert properties.author == ""


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("D:20240102030405Z", datetime(2024, 1, 2, 3, 4, 5, tzinfo=timezone.utc)),
        ("D:20240102030405+01'00'", datetime(2024, 1, 2, 2, 4, 5, tzinfo=timezone.utc)),
        ("D:20240102030405-05'30", datetime(2024, 1, 2, 8, 34, 5, tzinfo=timezone.utc)),
        ("D:2024", datetime(2024, 1, 1, tzinfo=timezone.utc)),
        ("D:20241340", None),
        ("", None),
        (None, None),
        ("yesterday", None),
    ],
)
def test_parse_pdf_date(value, expected):
    assert parse_pdf_date(value) == expected
