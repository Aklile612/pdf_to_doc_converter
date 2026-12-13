from __future__ import annotations

import os

import pytest

from pdf2doc.cli import main


def test_main_success_exits_zero_and_reports_output(valid_pdf, tmp_path, capsys):
    output_path = str(tmp_path / "out.docx")

    exit_code = main([valid_pdf, "-o", output_path])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert output_path in captured.out
    assert os.path.exists(output_path)


def test_main_missing_file_exits_nonzero_with_message(tmp_path, capsys):
    missing = str(tmp_path / "does_not_exist.pdf")

    exit_code = main([missing])

    captured = capsys.readouterr()
    assert exit_code != 0
    assert "not found" in captured.err


def test_main_non_pdf_extension_exits_nonzero_with_message(not_a_pdf, capsys):
    exit_code = main([not_a_pdf])

    captured = capsys.readouterr()
    assert exit_code != 0
    assert "not a PDF" in captured.err


def test_main_existing_output_without_force_exits_nonzero(valid_pdf, tmp_path, capsys):
    output_path = tmp_path / "out.docx"
    output_path.write_text("already here")

    exit_code = main([valid_pdf, "-o", str(output_path)])

    captured = capsys.readouterr()
    assert exit_code != 0
    assert "already exists" in captured.err


def test_main_existing_output_with_force_succeeds(valid_pdf, tmp_path, capsys):
    output_path = tmp_path / "out.docx"
    output_path.write_text("already here")

    exit_code = main([valid_pdf, "-o", str(output_path), "--force"])

    assert exit_code == 0


def test_main_corrupt_pdf_exits_nonzero(corrupt_pdf, capsys):
    exit_code = main([corrupt_pdf])

    captured = capsys.readouterr()
    assert exit_code != 0
    assert "pdf2doc:" in captured.err


def test_main_page_range_flags_are_passed_through(multi_page_pdf, tmp_path):
    output_path = str(tmp_path / "range.docx")

    exit_code = main([multi_page_pdf, "-o", output_path, "--start", "0", "--end", "2"])

    assert exit_code == 0


def test_main_engine_flag_selects_pdf2docx(valid_pdf, tmp_path):
    pytest.importorskip("pdf2docx")
    output_path = str(tmp_path / "out.docx")

    exit_code = main([valid_pdf, "-o", output_path, "--engine", "pdf2docx"])

    assert exit_code == 0
    assert os.path.exists(output_path)


def test_main_password_opens_encrypted_pdf(encrypted_pdf, tmp_path):
    output_path = str(tmp_path / "out.docx")

    exit_code = main([encrypted_pdf, "-o", output_path, "--password", "secret123"])

    assert exit_code == 0
    assert os.path.exists(output_path)


def test_main_encrypted_pdf_without_password_explains_the_option(encrypted_pdf, capsys):
    exit_code = main([encrypted_pdf])

    assert exit_code != 0
    assert "--password" in capsys.readouterr().err
