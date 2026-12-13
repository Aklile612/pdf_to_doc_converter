# pdf2doc

[![CI](https://github.com/HenokAsaye/pdf_to_doc_converter/actions/workflows/ci.yml/badge.svg)](https://github.com/HenokAsaye/pdf_to_doc_converter/actions/workflows/ci.yml)

A simple, open-source command-line tool to convert PDF files to Word (`.docx`)
documents.

> **Status:** early development. OCR for scanned PDFs, batch conversion, and
> full documentation are tracked in the project
> [issues](https://github.com/HenokAsaye/pdf_to_doc_converter/issues).

## Install (from source)

Requires Python 3.10 or newer.

```bash
pip install -e .
```

## Usage

```bash
pdf2doc input.pdf                       # writes input.docx
pdf2doc input.pdf -o output.docx        # choose the output path
pdf2doc input.pdf --start 0 --end 5     # convert only pages 0-4
pdf2doc input.pdf --force               # overwrite an existing output file
pdf2doc input.pdf --engine pdf2docx     # use the pdf2docx engine (see below)
```

The default `layout` engine rebuilds each page as editable Word paragraphs:
it keeps alignment, tab-aligned columns (such as dates on the right), bullets,
line spacing, rules, links, and bordered tables, and it places page breaks
where the PDF has them. If a font used in the PDF isn't installed, Word
substitutes a similar one, so lines may wrap a little differently.

The `pdf2docx` engine is optional and needs an extra install:

```bash
pip install "pdf2doc[pdf2docx]"
```

## Docker

```bash
docker build -t pdf2doc .
docker run --rm -v "$PWD":/data pdf2doc /data/input.pdf
```

## Development

Dependency versions are pinned in `uv.lock`, so every contributor and CI run
uses exactly the same packages. With [uv](https://docs.astral.sh/uv/):

```bash
uv sync --extra dev --extra pdf2docx   # create .venv from uv.lock
uv run pytest                          # run tests
uv run pytest tests/unit               # fast tests of single layout steps
uv run pytest --update-snapshots       # record an intended output change
uv run ruff check .                    # lint
uv run ruff format .                   # format
```

After changing dependencies in `pyproject.toml`, run `uv lock` and commit the
updated `uv.lock`. CI fails if the lock file is out of date.

Without uv, `pip install -e ".[dev,pdf2docx]"` also works, but installs the
latest matching versions instead of the locked ones.

Converting the same PDF twice gives byte-identical `.docx` files, so an output
change always means the code or a dependency changed.

`tests/snapshots/` holds a readable description of the converted output of
each sample document in `tests/samples.py`. If your change alters the output,
the snapshot test shows the difference; if the change is intended, update the
snapshots and commit them with your change so reviewers can see it.

## License

[MIT](LICENSE)
