"""The ``tracehound`` command: scan a username and print the verdicts.

Parsing, execution and rendering are kept separate so each can be tested on its
own and so a future command (serve, correlate) slots in without disturbing this
one.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from ... import __version__
from ...catalog import load_effective_sites
from ...catalog.loader import CatalogError
from ...engine.config import ScanConfig
from ...engine.models import ScanReport, Verdict
from ...engine.scanner import Scanner
from ...report import ReportExporter, report_to_json

_SYMBOL = {
    Verdict.FOUND: "[+]",
    Verdict.NOT_FOUND: "[-]",
    Verdict.MAYBE: "[?]",
    Verdict.ERROR: "[!]",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tracehound",
        description="Hunt a username's trail across the public web and judge each hit.",
    )
    parser.add_argument("username", help="the username to search for")
    parser.add_argument("--version", action="version", version=f"tracehound {__version__}")
    parser.add_argument(
        "-c", "--concurrency", type=int, default=50, help="parallel requests (default: 50)"
    )
    parser.add_argument(
        "-t", "--timeout", type=float, default=10.0, help="per-request timeout seconds"
    )
    parser.add_argument("--retries", type=int, default=2, help="retries on transient failures")
    parser.add_argument("--sites", type=Path, default=None, help="path to a custom catalogue JSON")
    parser.add_argument("--proxy", default=None, help="http(s) proxy URL")
    parser.add_argument("--allow-private", action="store_true", help="allow non-public addresses")
    parser.add_argument("--only-found", action="store_true", help="print only Found results")
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    parser.add_argument(
        "-o", "--output", type=Path, default=None, help="directory to write report files"
    )
    parser.add_argument(
        "--format",
        default="json",
        help="comma-separated output formats for --output (json,csv)",
    )
    return parser


def _config_from_args(args: argparse.Namespace) -> ScanConfig:
    return ScanConfig(
        concurrency=max(1, args.concurrency),
        timeout=args.timeout,
        retries=max(0, args.retries),
        proxy=args.proxy,
        allow_private=args.allow_private,
        output_dir=args.output or Path("results"),
    )


def render_table(report: ScanReport, *, only_found: bool) -> str:
    checks = report.found if only_found else report.checks
    order = {Verdict.FOUND: 0, Verdict.MAYBE: 1, Verdict.NOT_FOUND: 2, Verdict.ERROR: 3}
    checks = sorted(checks, key=lambda c: (order[c.verdict], c.site))
    lines = [f"{_SYMBOL[c.verdict]} {c.site:<16} {c.final_url}" for c in checks]
    summary = report.summary()
    footer = (
        f"\n{summary['found']} found, {summary['maybe']} maybe, "
        f"{summary['not_found']} not found, {summary['error']} error "
        f"across {len(report.checks)} sites in {report.elapsed:.1f}s"
    )
    return "\n".join(lines) + footer


async def _scan(args: argparse.Namespace) -> ScanReport:
    sites = load_effective_sites(args.sites)
    scanner = Scanner(_config_from_args(args))
    return await scanner.scan(args.username, sites)


def run(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = asyncio.run(_scan(args))
    except CatalogError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(report_to_json(report))
    else:
        print(render_table(report, only_found=args.only_found))

    if args.output is not None:
        formats = [f.strip() for f in args.format.split(",") if f.strip()]
        try:
            written = ReportExporter(args.output).write(report, formats)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        for fmt, path in written.items():
            print(f"wrote {fmt}: {path}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> None:
    raise SystemExit(run(argv))
