"""Work out which PDFs a command line names, and where each one's .docx goes."""

from __future__ import annotations

import os
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from pdf2doc.validation import ValidationError, default_output_path, validate_input_path


@dataclass(frozen=True)
class BatchItem:
    """One PDF to convert, or an input that cannot be converted."""

    source: str
    output: str = ""
    problem: str | None = None
    """Why source cannot be converted, or None when it can be tried."""


def plan_batch(
    inputs: Iterable[str], out_dir: str | None = None, recursive: bool = False
) -> list[BatchItem]:
    """List every PDF that inputs (files and folders) name, once each.

    A .docx goes beside its PDF, or into out_dir, where files from a folder keep
    their place below that folder. recursive includes subfolders. Two PDFs never
    share an output: the later one is reported as a problem.
    """
    items: list[BatchItem] = []
    seen: set[str] = set()
    writers: dict[str, str] = {}
    for given in inputs:
        for item, base in _expand(given, recursive):
            if item.problem is not None:
                items.append(item)
                continue
            source = item.source
            if _key(source) in seen:
                continue
            seen.add(_key(source))
            placed = source
            if out_dir is not None:
                placed = os.path.join(out_dir, os.path.relpath(source, base))
            output = default_output_path(placed)
            writer = writers.setdefault(_key(output), source)
            problem = None
            if writer != source:
                problem = (
                    f"'{source}' would be written to '{output}', like '{writer}'. "
                    "Convert it separately."
                )
            items.append(BatchItem(source, output, problem))
    return items


def _expand(given: str, recursive: bool) -> Iterator[tuple[BatchItem, str]]:
    """The PDFs that one input names, each with the folder its output path is
    relative to."""
    if not os.path.isdir(given):
        try:
            validate_input_path(given)
        except ValidationError as exc:
            yield BatchItem(given, problem=str(exc)), ""
        else:
            yield BatchItem(given), os.path.dirname(given) or os.curdir
        return

    found = False
    for item in _walk(given, recursive):
        found = True
        yield item, given
    if not found:
        hint = "" if recursive else " Use --recursive to include its subfolders."
        yield BatchItem(given, problem=f"No PDF files in folder '{given}'.{hint}"), given


def _walk(folder: str, recursive: bool) -> Iterator[BatchItem]:
    """The PDFs in folder in name order, leaving out hidden files and folders."""
    unreadable: list[OSError] = []
    for parent, folders, names in os.walk(folder, onerror=unreadable.append):
        folders[:] = sorted(name for name in folders if recursive and not name.startswith("."))
        for name in sorted(names):
            if name.lower().endswith(".pdf") and not name.startswith("."):
                yield BatchItem(os.path.join(parent, name))
    for error in unreadable:
        yield BatchItem(
            error.filename, problem=f"Could not read folder '{error.filename}': {error.strerror}"
        )


def _key(path: str) -> str:
    """A form of path that is equal for two spellings of the same file."""
    return os.path.normcase(os.path.abspath(path))
