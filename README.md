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
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD":/data pdf2doc /data/input.pdf
```

`--user` lets the container write the `.docx` into your folder as you.

## Troubleshooting

- **The text looks right but lines wrap differently.** The PDF uses a font
  that isn't installed, so Word substitutes a similar one. Install the font
  (its name is in Word's font box) and reopen the file.
- **The output is empty or missing text.** The PDF is probably a scan: its
  pages are images with no text layer. OCR support is planned (#8).
- **"is password-protected".** Remove the password with the tool that created
  the PDF, then convert again.
- **"The 'pdf2docx' engine needs the optional pdf2docx package".** Install
  the extra: `pip install "pdf2doc[pdf2docx]"`.
- **Docker: "Permission denied" writing the output.** Add
  `--user "$(id -u):$(id -g)"` to `docker run`, as shown above.
- **Something else looks wrong.** Open a
  [bug report](https://github.com/HenokAsaye/pdf_to_doc_converter/issues/new/choose)
  with the command you ran and, if you can share it, the PDF.

## Contributing

Contributions are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md) for
setup and workflow, and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how
the code is organised. Quick reference:

```bash
uv sync --extra dev --extra pdf2docx   # exact versions from uv.lock
uv run pre-commit install              # lint and format on every commit
uv run pytest                          # all tests
uv run pytest tests/unit               # fast tests of single layout steps
uv run pytest --update-snapshots       # record an intended output change
```

Converting the same PDF twice gives byte-identical `.docx` files, and
`tests/snapshots/` records the expected output of each sample document, so
any change in output shows up in review.

## License

[MIT](LICENSE)
