"""Enforce the dependency rules described in docs/ARCHITECTURE.md."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

LAYOUT = Path(__file__).resolve().parents[2] / "pdf2doc" / "layout"

FORBIDDEN = {
    "extract": ("pdf2doc.layout.analyze", "pdf2doc.layout.render", "docx"),
    "analyze": ("pdf2doc.layout.extract", "pdf2doc.layout.render", "docx", "pymupdf"),
    "render": ("pdf2doc.layout.extract", "pdf2doc.layout.analyze", "pymupdf"),
}


def _imports(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


@pytest.mark.parametrize("step", sorted(FORBIDDEN))
def test_layout_step_does_not_import_what_it_must_not(step):
    violations = [
        f"{path.relative_to(LAYOUT)} imports {name}"
        for path in sorted((LAYOUT / step).glob("*.py"))
        for name in _imports(path)
        if any(name == banned or name.startswith(f"{banned}.") for banned in FORBIDDEN[step])
    ]

    assert violations == []
