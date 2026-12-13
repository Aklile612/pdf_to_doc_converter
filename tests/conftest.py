"""Shared pytest fixtures: PDF files generated on the fly, so no binary
fixtures need to be committed to the repo."""

from __future__ import annotations

import pymupdf
import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--update-snapshots",
        action="store_true",
        help="Rewrite tests/snapshots/ from the current output instead of comparing.",
    )


@pytest.fixture
def valid_pdf(tmp_path):
    """A single-page PDF with real, extractable text."""
    path = tmp_path / "valid.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Hello pdf2doc test document.")
    doc.save(path)
    doc.close()
    return str(path)


@pytest.fixture
def multi_page_pdf(tmp_path):
    """A three-page PDF, each page with distinct text."""
    path = tmp_path / "multi.pdf"
    doc = pymupdf.open()
    for i in range(3):
        page = doc.new_page()
        page.insert_text((72, 72), f"Page {i + 1} content")
    doc.save(path)
    doc.close()
    return str(path)


@pytest.fixture
def encrypted_pdf(tmp_path):
    """A password-protected PDF."""
    path = tmp_path / "encrypted.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "secret")
    doc.save(
        path,
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw="secret123",
        owner_pw="owner123",
    )
    doc.close()
    return str(path)


@pytest.fixture
def corrupt_pdf(tmp_path):
    """A file with a .pdf extension that is not a valid PDF."""
    path = tmp_path / "corrupt.pdf"
    path.write_bytes(b"this is not a real pdf file")
    return str(path)


@pytest.fixture
def not_a_pdf(tmp_path):
    """A real file whose extension is not .pdf."""
    path = tmp_path / "notes.txt"
    path.write_text("hello")
    return str(path)
