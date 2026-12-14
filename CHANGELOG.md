# Changelog

All notable changes to pdf2doc are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/). Until 1.0, minor versions may
include breaking changes.

## [Unreleased]

### Added
- OCR for scanned and image-only PDFs, via Tesseract (the `ocr` extra:
  `pip install "pdf2doc-layout[ocr]"`). Recognized words are rebuilt as
  positioned, editable text, so the page's layout is kept. Choose it with the
  `--ocr` flag (`auto`, the default, `force`, or `off`) or the `ocr` argument
  to `convert()`. A missing Tesseract raises a clear install message.

## [0.1.0] - 2026-12-13

First public release.

### Added
- Layout reconstruction engine (the default) that rebuilds each PDF page as
  editable Word paragraphs. It keeps alignment, indents, tab-aligned columns,
  bullets, line spacing, rules, links, bordered tables, and page breaks.
- Python API: `pdf2doc.convert()` accepts a PDF path, bytes, or binary stream,
  writes to a path or binary stream, and supports `start`/`end`, `pages`,
  `password`, `engine`, and `LayoutConfig`.
- `pdf2doc.Converter` and `pdf2doc.parse` with pdf2docx's argument names and
  order, for migrating from pdf2docx by changing only the import.
- `pdf2doc` command-line tool with `--output`, `--start`, `--end`,
  `--password`, `--force`, and `--engine`.
- Optional pdf2docx engine: `pip install "pdf2doc-layout[pdf2docx]"`.
- Byte-identical output for identical input, with document properties taken
  from the PDF's metadata.
- Type hints (`py.typed`).

[Unreleased]: https://github.com/HenokAsaye/pdf_to_doc_converter/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/HenokAsaye/pdf_to_doc_converter/releases/tag/v0.1.0
