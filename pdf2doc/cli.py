"""Command-line entry point for pdf2doc."""

from __future__ import annotations

import argparse
import sys

from pdf2doc import __version__
from pdf2doc.api import ConversionError, convert
from pdf2doc.engines import DEFAULT_ENGINE, engine_names, get_engine
from pdf2doc.layout import OcrMode, check_language
from pdf2doc.validation import (
    ValidationError,
    check_overwrite,
    resolve_output_path,
    validate_input_path,
)


def _worker_count(value: str) -> int:
    try:
        count = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid int value: {value!r}") from None
    if count < 1:
        raise argparse.ArgumentTypeError("must be 1 or greater")
    return count


def _language(value: str) -> str:
    try:
        return check_language(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="pdf2doc",
        description="Convert a PDF file to a Word (.docx) document.",
    )
    parser.add_argument(
        "input",
        help="Path to the source PDF file.",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Output .docx path (default: same name as the input PDF).",
    )
    parser.add_argument(
        "--start",
        type=int,
        help="First page to convert (0-based). Default: the first page.",
    )
    parser.add_argument(
        "--end",
        type=int,
        help="Page to stop before (0-based, exclusive). Default: the last page.",
    )
    parser.add_argument(
        "--password",
        help="Password of an encrypted PDF.",
    )
    parser.add_argument(
        "--ocr",
        choices=[mode.value for mode in OcrMode],
        default=OcrMode.AUTO.value,
        help="Read scanned or image-only pages as text with OCR: 'auto' (default) "
        "only on scanned pages, 'force' on every page, 'off' never. "
        "Needs the 'ocr' extra and Tesseract installed.",
    )
    parser.add_argument(
        "--lang",
        type=_language,
        metavar="LANGS",
        help="Languages OCR reads, as Tesseract codes joined by '+', such as "
        "'amh' or 'eng+fra' (default: eng). Each needs its Tesseract language pack.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite the output file if it already exists.",
    )
    parser.add_argument(
        "--workers",
        type=_worker_count,
        default=1,
        metavar="N",
        help="Convert pages in N worker processes (default: 1). More workers "
        "speed up long documents; the output is identical. Used by the layout "
        "engine only; the pdf2docx engine ignores it.",
    )
    engines = "; ".join(f"'{name}' {get_engine(name).description}" for name in engine_names())
    parser.add_argument(
        "--engine",
        choices=engine_names(),
        default=DEFAULT_ENGINE,
        help=f"Conversion engine: {engines}.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the command-line interface.

    Returns a process exit code (0 on success, non-zero on failure).
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        validate_input_path(args.input)
        output_path = resolve_output_path(args.input, args.output)
        check_overwrite(output_path, args.force)

        result = convert(
            args.input,
            output_path,
            start=args.start,
            end=args.end,
            password=args.password,
            engine=args.engine,
            ocr=args.ocr,
            lang=args.lang,
            workers=args.workers,
        )
    except (ValidationError, ConversionError) as exc:
        print(f"pdf2doc: {exc}", file=sys.stderr)
        return 1

    print(
        f"Converted {result.pages_converted} page(s) to '{result.output_path}': "
        f"{result.native_pages} native, {result.ocr_pages} via OCR."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
