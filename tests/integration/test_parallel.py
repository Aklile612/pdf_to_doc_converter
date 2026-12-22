"""Converting pages in parallel must match a single-process run exactly."""

from __future__ import annotations

from pathlib import Path

import pytest

from pdf2doc import Converter
from pdf2doc.api import convert
from pdf2doc.cli import main
from tests.pdfs import LEFT, LOREM, PITCH, SIZE, build_pdf, wrap


def _draw(page, index: int) -> None:
    y = 72.0
    page.insert_text((LEFT, y), f"Page {index + 1}", fontsize=14)
    y += PITCH * 2
    for line in wrap(LOREM, width=468.0):
        page.insert_text((LEFT, y), line, fontsize=SIZE)
        y += PITCH


@pytest.fixture
def long_pdf(tmp_path) -> str:
    """A twelve-page PDF with real, extractable text on every page."""
    return build_pdf(tmp_path, _draw, pages=12)


def test_parallel_output_is_byte_identical_to_single_process(long_pdf, tmp_path):
    single, parallel = tmp_path / "single.docx", tmp_path / "parallel.docx"

    one = convert(long_pdf, str(single), workers=1)
    many = convert(long_pdf, str(parallel), workers=4)

    assert one.pages_converted == many.pages_converted == 12
    assert single.read_bytes() == parallel.read_bytes()


def test_parallel_conversion_from_bytes_matches_single_process(long_pdf, tmp_path):
    data = Path(long_pdf).read_bytes()
    single, parallel = tmp_path / "single.docx", tmp_path / "parallel.docx"

    convert(data, str(single), workers=1)
    convert(data, str(parallel), workers=3)

    assert single.read_bytes() == parallel.read_bytes()


def test_converter_multi_processing_matches_single_process(long_pdf, tmp_path):
    single, parallel = tmp_path / "single.docx", tmp_path / "parallel.docx"

    Converter(long_pdf).convert(single)
    Converter(long_pdf).convert(parallel, multi_processing=True, cpu_count=2)

    assert single.read_bytes() == parallel.read_bytes()


def test_pdf2docx_engine_ignores_workers(multi_page_pdf, tmp_path):
    pytest.importorskip("pdf2docx")
    output = tmp_path / "out.docx"

    result = convert(multi_page_pdf, str(output), engine="pdf2docx", workers=2)

    assert result.pages_converted >= 1
    assert output.exists()


def test_workers_below_one_is_rejected(valid_pdf, tmp_path):
    with pytest.raises(ValueError, match="workers must be 1 or greater"):
        convert(valid_pdf, str(tmp_path / "out.docx"), workers=0)


def test_cli_accepts_workers(long_pdf, tmp_path):
    output = tmp_path / "out.docx"

    exit_code = main([long_pdf, "-o", str(output), "--workers", "2"])

    assert exit_code == 0
    assert output.exists()


def test_cli_rejects_workers_below_one(valid_pdf, tmp_path):
    with pytest.raises(SystemExit) as caught:
        main([valid_pdf, "-o", str(tmp_path / "out.docx"), "--workers", "0"])

    assert caught.value.code == 2


def test_on_progress_reports_single_process_pages_in_order(multi_page_pdf, tmp_path):
    calls = []

    convert(
        multi_page_pdf,
        str(tmp_path / "out.docx"),
        workers=1,
        on_progress=lambda *c: calls.append(c),
    )

    assert calls == [(0, 3), (1, 3), (2, 3), (3, 3)]


def test_on_progress_reports_whole_chunks_with_several_workers(long_pdf, tmp_path):
    calls = []

    convert(long_pdf, str(tmp_path / "out.docx"), workers=4, on_progress=lambda *c: calls.append(c))

    assert calls[0] == (0, 12)
    assert calls[-1] == (12, 12)
    assert [done for done, _ in calls] == sorted(done for done, _ in calls)
    assert sum(1 for done, _ in calls if done) == 4  # one report per worker's chunk


def test_pdf2docx_engine_ignores_on_progress(multi_page_pdf, tmp_path):
    pytest.importorskip("pdf2docx")
    calls = []

    convert(
        multi_page_pdf,
        str(tmp_path / "out.docx"),
        engine="pdf2docx",
        on_progress=lambda *c: calls.append(c),
    )

    assert calls == []
