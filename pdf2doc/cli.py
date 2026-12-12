"""Command-line entry point for pdf2doc.

NOTE: This is the packaging skeleton created in issue #1. It provides a
working ``--help`` / ``--version`` and the argument surface, which is
enough for the console script to install and run. The full conversion
behaviour (output defaults, page ranges, friendly errors) is implemented
in issue #4.
"""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from pdf2doc import __version__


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
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Run the command-line interface.

    Returns a process exit code (0 on success, non-zero on failure).
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    # Full conversion wiring lands in issue #4.
    print(
        f"pdf2doc {__version__}: conversion is not implemented yet "
        f"(tracked in issues #3 and #4).\n"
        f"Requested: {args.input!r} -> {args.output or '<default .docx>'!r}",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
