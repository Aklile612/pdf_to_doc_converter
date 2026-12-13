"""Document properties from the PDF's metadata."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pymupdf

from pdf2doc.layout.model import DocumentInfo

_PDF_DATE = re.compile(
    r"D:(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?(?:([Zz+-])(\d{2})?'?(\d{2})?'?)?"
)


def read_info(document: pymupdf.Document) -> DocumentInfo:
    metadata = document.metadata or {}
    return DocumentInfo(
        title=_text(metadata.get("title")),
        author=_text(metadata.get("author")),
        subject=_text(metadata.get("subject")),
        keywords=_text(metadata.get("keywords")),
        created=parse_pdf_date(metadata.get("creationDate")),
        modified=parse_pdf_date(metadata.get("modDate")),
    )


def parse_pdf_date(value: str | None) -> datetime | None:
    """Parse a PDF date string such as "D:20240102030405+01'00'" to UTC.

    A date without a time zone is taken as UTC. Returns None if value is
    missing or malformed.
    """
    match = _PDF_DATE.match((value or "").strip())
    if match is None:
        return None
    year, month, day, hour, minute, second, sign, tz_hours, tz_minutes = match.groups()
    try:
        moment = datetime(
            int(year),
            int(month or 1),
            int(day or 1),
            int(hour or 0),
            int(minute or 0),
            int(second or 0),
        )
    except ValueError:
        return None
    offset = timedelta(hours=int(tz_hours or 0), minutes=int(tz_minutes or 0))
    zone = timezone(-offset if sign == "-" else offset)
    return moment.replace(tzinfo=zone).astimezone(timezone.utc)


def _text(value: str | None) -> str:
    return (value or "").strip()
