"""Command-line entry point for pdf2doc."""

from __future__ import annotations

import argparse
import os
import sys
from typing import TextIO

from pdf2doc import __version__
from pdf2doc.api import ConversionError, convert
from pdf2doc.batch import BatchItem, plan_batch
from pdf2doc.engines import DEFAULT_ENGINE, engine_names, get_engine
from pdf2doc.layout import OcrMode, check_language
from pdf2doc.validation import ValidationError, check_overwrite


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
        description="Convert PDF files to Word (.docx) documents.",
    )
    parser.add_argument(
        "inputs",
        nargs="+",
        metavar="input",
        help="PDF files to convert, or folders whose PDFs to convert.",
    )
    destination = parser.add_mutually_exclusive_group()
    destination.add_argument(
        "-o",
        "--output",
        help="Output .docx path, for a single PDF (default: same name as the PDF).",
    )
    destination.add_argument(
        "--out-dir",
        metavar="DIR",
        help="Folder to write the .docx files to, created if missing (default: beside each PDF).",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Also convert PDFs in the subfolders of the given folders. With "
        "--out-dir, the subfolders are recreated there.",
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
        help="Overwrite output files that already exist.",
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

    Returns a process exit code: 0 when every PDF was converted, 1 when any
    failed.
    """
    parser = build_parser()
    args = parser.parse_intermixed_args(argv)
    batch = len(args.inputs) > 1 or os.path.isdir(args.inputs[0])
    if batch and args.output is not None:
        parser.error("--output names a single file; use --out-dir for several PDFs or a folder")
    if (
        args.out_dir is not None
        and os.path.exists(args.out_dir)
        and not os.path.isdir(args.out_dir)
    ):
        parser.error(f"--out-dir is not a folder: '{args.out_dir}'")

    items = plan_batch(args.inputs, args.out_dir, args.recursive)
    failed = 0
    for item in items:
        try:
            summary = _convert(item, args)
        except (ValidationError, ConversionError, OSError) as exc:
            failed += 1
            name = f"{item.source}: " if batch and item.problem is None else ""
            _report(f"pdf2doc: {name}{exc}", sys.stderr)
        else:
            _report(summary)
    if batch:
        _report(f"Done: {len(items) - failed} succeeded, {failed} failed.")
    return 1 if failed else 0


def _convert(item: BatchItem, args: argparse.Namespace) -> str:
    """Convert one PDF and return a line saying what was done."""
    if item.problem is not None:
        raise ValidationError(item.problem)
    output = item.output if args.output is None else args.output
    check_overwrite(output, args.force)
    if args.out_dir is not None:
        os.makedirs(os.path.dirname(output) or os.curdir, exist_ok=True)

    result = convert(
        item.source,
        output,
        start=args.start,
        end=args.end,
        password=args.password,
        engine=args.engine,
        ocr=args.ocr,
        lang=args.lang,
        workers=args.workers,
    )
    return (
        f"Converted {result.pages_converted} page(s) to '{result.output_path}': "
        f"{result.native_pages} native, {result.ocr_pages} via OCR."
    )


def _report(message: str, stream: TextIO | None = None) -> None:
    """Print message at once, escaping what the terminal's encoding cannot show,
    so that an unusual file name does not stop a batch."""
    stream = stream or sys.stdout
    encoding = stream.encoding or "utf-8"
    text = message.encode(encoding, "backslashreplace").decode(encoding)
    print(text, file=stream, flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
