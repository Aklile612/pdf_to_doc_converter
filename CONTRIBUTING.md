# Contributing to pdf2doc

Thanks for helping. This guide takes you from a fresh clone to an open pull
request. For how the code is organised, read
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Set up

You need Python 3.10 or newer, git, and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/HenokAsaye/pdf_to_doc_converter.git
cd pdf_to_doc_converter
uv sync --extra dev --extra pdf2docx   # exact versions from uv.lock
uv run pre-commit install              # lint and format on every commit
uv run pytest                          # everything should pass
```

`uv sync` creates `.venv/`. Use `uv run <command>`, or activate it with
`source .venv/bin/activate`.

Without uv, `python -m venv .venv` and `pip install -e ".[dev,pdf2docx]"`
also work, but install the newest matching versions rather than the locked
ones, so your results can differ from CI's.

## Make a change

1. **Find or open an issue** describing the bug or feature, so the approach
   can be agreed before you write code.
2. **Create a branch** from `main`: `git checkout -b fix/short-description`.
3. **Write the change and its tests.**
   - Logic inside one layout step: add a unit test in `tests/unit/` that
     builds model objects with `tests/factories.py`.
   - Behaviour of a whole conversion: add an integration test in
     `tests/integration/` that builds its PDF with `tests/pdfs.py`.
   - Never commit binary PDFs or `.docx` files; generate them in code.
4. **Run the checks**:
   ```bash
   uv run pytest
   uv run ruff check .
   uv run ruff format .
   ```
5. **If the converted output changed on purpose**, run
   `uv run pytest --update-snapshots`, look at the diff in
   `tests/snapshots/`, and commit it with your change. If the output changed
   by accident, fix the code instead.
6. **Open a pull request** against `main`, link the issue (`Closes #123`), and
   fill in the template.

## Conventions

- **Formatting and lint**: ruff, configured in `pyproject.toml`. The
  pre-commit hook and CI run the same checks.
- **Comments**: explain *why*, not *what*. Keep docstrings short; don't
  restate the function signature.
- **Thresholds**: numbers that decide how a PDF is interpreted go in
  `LayoutConfig` (`pdf2doc/layout/config.py`) with a docstring, never inline.
- **Dependencies**: add them to `pyproject.toml`, run `uv lock`, and commit
  `uv.lock`. CI fails if the lock is out of date. Optional engines get an
  optional extra rather than a required dependency.
- **Errors for users**: raise `ConversionError` (or `ValidationError` for
  paths) with a message that says what went wrong and what to do.
- **Commits**: small and focused, with a message that says what the commit
  does, for example `Detect centred headings in multi-line paragraphs`.

## Reporting bugs

Use the bug report template. A PDF that reproduces the problem helps most.
Only attach PDFs you are allowed to share, and remove anything personal
first.

## Code of conduct

Everyone taking part is expected to follow the
[code of conduct](CODE_OF_CONDUCT.md).

## Releasing

Maintainers publish new versions as described in
[docs/RELEASING.md](docs/RELEASING.md).
