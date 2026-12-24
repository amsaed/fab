"""Command line interface: python -m fabqa --product-dir products/<slug>."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .runner import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fabqa",
        description="34 automated checks — Fab submission gate (المصنع)",
    )
    parser.add_argument("--product-dir", required=True, type=Path,
                        help="path to products/<slug>")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--strict-warnings", action="store_true",
                        help="treat warnings as failures")
    parser.add_argument("--quiet", action="store_true", help="summary only")
    args = parser.parse_args(argv)

    try:
        report = run(args.product_dir)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report.to_json(), indent=2, ensure_ascii=False))
    elif args.quiet:
        print(f"{report.passed}/{report.total} passed, "
              f"{report.failed} failed, {report.warned} warnings")
    else:
        print(report.format_text())

    if report.failed:
        return 1
    if args.strict_warnings and report.warned:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
