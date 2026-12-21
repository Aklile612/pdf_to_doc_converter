from __future__ import annotations

import os

import pytest

from pdf2doc.batch import plan_batch


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """A folder tree of empty files; plan_batch looks only at their paths."""
    monkeypatch.chdir(tmp_path)
    for name in (
        "docs/b.pdf",
        "docs/a.PDF",
        "docs/notes.txt",
        "docs/._a.pdf",
        "docs/.git/x.pdf",
        "docs/sub/a.pdf",
        "docs/sub/deep/c.pdf",
        "other/b.pdf",
        "single.pdf",
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    return tmp_path


def _plan(*inputs, **options):
    """The planned outputs by source, with / in every path."""
    items = plan_batch(inputs, **options)
    assert [item.problem for item in items if item.problem] == []
    return {_posix(item.source): _posix(item.output) for item in items}


def _posix(path):
    return path.replace(os.sep, "/")


def test_folder_gives_its_own_pdfs_beside_the_sources(folder):
    assert _plan("docs") == {"docs/a.PDF": "docs/a.docx", "docs/b.pdf": "docs/b.docx"}


def test_recursive_keeps_the_subfolders_in_the_output_folder(folder):
    assert _plan("docs", out_dir="out", recursive=True) == {
        "docs/a.PDF": "out/a.docx",
        "docs/b.pdf": "out/b.docx",
        "docs/sub/a.pdf": "out/sub/a.docx",
        "docs/sub/deep/c.pdf": "out/sub/deep/c.docx",
    }


def test_single_files_go_directly_into_the_output_folder(folder):
    assert _plan("single.pdf", "docs/sub/a.pdf", out_dir="out") == {
        "single.pdf": "out/single.docx",
        "docs/sub/a.pdf": "out/a.docx",
    }


def test_a_pdf_named_twice_is_converted_once(folder):
    absolute = str(folder / "docs" / "b.pdf")

    assert list(_plan("docs/b.pdf", "docs", absolute)) == ["docs/b.pdf", "docs/a.PDF"]


def test_two_pdfs_with_the_same_output_are_reported(folder):
    items = plan_batch(["docs/b.pdf", "other/b.pdf"], out_dir="out")

    assert items[0].problem is None
    assert "docs/b.pdf" in items[1].problem
    assert "other/b.pdf" in items[1].problem


def test_an_unusable_input_does_not_claim_an_output(folder):
    (folder / "docs" / "b.txt").touch()

    items = plan_batch(["docs/b.txt", "missing.pdf", "docs/b.pdf"])

    assert "not a PDF" in items[0].problem
    assert "not found" in items[1].problem
    assert items[2].problem is None


def test_a_folder_without_pdfs_suggests_recursive(folder):
    (folder / "outer" / "inner").mkdir(parents=True)

    (flat,) = plan_batch(["outer"])
    (deep,) = plan_batch(["outer"], recursive=True)

    assert "No PDF files" in flat.problem and "--recursive" in flat.problem
    assert "No PDF files" in deep.problem and "--recursive" not in deep.problem


def test_an_unreadable_subfolder_is_reported(folder, monkeypatch):
    real_scandir = os.scandir

    def scandir(path):
        if os.path.basename(path) == "sub":
            raise PermissionError(13, "Permission denied", path)
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", scandir)

    items = plan_batch(["docs"], recursive=True)

    assert [item.problem is None for item in items] == [True, True, False]
    assert "Permission denied" in items[2].problem
