from __future__ import annotations

import pytest

from pdf2doc.validation import (
    ValidationError,
    check_overwrite,
    default_output_path,
    resolve_output_path,
    validate_input_path,
)


def test_validate_input_path_accepts_valid_pdf(valid_pdf):
    assert validate_input_path(valid_pdf) == valid_pdf


def test_validate_input_path_rejects_missing_file(tmp_path):
    missing = str(tmp_path / "does_not_exist.pdf")
    with pytest.raises(ValidationError, match="not found"):
        validate_input_path(missing)


def test_validate_input_path_rejects_directory(tmp_path):
    with pytest.raises(ValidationError, match="not a file"):
        validate_input_path(str(tmp_path))


def test_validate_input_path_rejects_non_pdf_extension(not_a_pdf):
    with pytest.raises(ValidationError, match="not a PDF"):
        validate_input_path(not_a_pdf)


def test_default_output_path_replaces_extension():
    assert default_output_path("/a/b/report.pdf") == "/a/b/report.docx"


def test_default_output_path_is_case_insensitive_to_source_extension():
    assert default_output_path("/a/b/report.PDF") == "/a/b/report.docx"


def test_resolve_output_path_returns_given_path_when_set():
    assert resolve_output_path("in.pdf", "out.docx") == "out.docx"


def test_resolve_output_path_falls_back_to_default_when_none():
    assert resolve_output_path("in.pdf", None) == "in.docx"


def test_check_overwrite_allows_new_path(tmp_path):
    target = tmp_path / "new.docx"
    check_overwrite(str(target), force=False)  # should not raise


def test_check_overwrite_rejects_existing_path_without_force(tmp_path):
    target = tmp_path / "existing.docx"
    target.write_text("already here")
    with pytest.raises(ValidationError, match="already exists"):
        check_overwrite(str(target), force=False)


def test_check_overwrite_allows_existing_path_with_force(tmp_path):
    target = tmp_path / "existing.docx"
    target.write_text("already here")
    check_overwrite(str(target), force=True)  # should not raise
