# pdf2doc

[![CI](https://github.com/HenokAsaye/pdf_to_doc_converter/actions/workflows/ci.yml/badge.svg)](https://github.com/HenokAsaye/pdf_to_doc_converter/actions/workflows/ci.yml)

A simple, open-source command-line tool to convert PDF files to Word (`.docx`)
documents.

> **Status:** early development. OCR for scanned PDFs, batch conversion, and
> full documentation are tracked in the project
> [issues](https://github.com/HenokAsaye/pdf_to_doc_converter/issues).

## Install (from source)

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

```bash
pip install -e ".[dev]"
pytest          # run tests
ruff check .     # lint
ruff format .    # format
```

## License

[MIT](LICENSE)
