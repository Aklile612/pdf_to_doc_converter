"""Compare converted sample documents with their recorded snapshots.

A failure shows exactly which paragraphs, runs, or properties changed. If the
change is intended, run `pytest --update-snapshots` and commit the updated
files in tests/snapshots/ so reviewers can see the difference.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pdf2doc.api import convert
from tests.samples import SAMPLES
from tests.snapshot import describe_docx

SNAPSHOTS = Path(__file__).resolve().parent.parent / "snapshots"


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_converted_sample_matches_snapshot(name, tmp_path, request):
    output = tmp_path / f"{name}.docx"
    convert(SAMPLES[name](tmp_path), str(output))
    actual = describe_docx(str(output))
    snapshot = SNAPSHOTS / f"{name}.txt"

    if request.config.getoption("--update-snapshots"):
        snapshot.write_text(actual, encoding="utf-8")
        return

    assert snapshot.exists(), f"No snapshot for {name!r}; run pytest --update-snapshots"
    assert actual == snapshot.read_text(encoding="utf-8")
