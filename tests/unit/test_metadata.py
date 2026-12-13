from __future__ import annotations

from datetime import datetime, timezone

import pytest

from pdf2doc.layout.extract.metadata import parse_pdf_date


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
