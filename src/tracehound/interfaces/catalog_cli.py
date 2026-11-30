"""The ``tracehound-catalog`` command: manage the external site catalogue."""

from __future__ import annotations

import argparse
import asyncio
import sys
from dataclasses import asdict

from ..catalog.loader import CatalogError
from ..catalog.refresh import clear_cached_catalog, load_cached_catalog, refresh_catalog


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tracehound-catalog", description="Manage the external site catalogue."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    refresh = sub.add_parser("refresh", help="fetch and cache a catalogue from a URL")
    refresh.add_argument("url", help="http(s) URL of a catalogue JSON file")
    refresh.add_argument("--sha256", default=None, help="expected SHA-256 of the catalogue")
    sub.add_parser("info", help="show the cached catalogue's manifest")
    sub.add_parser("reset", help="delete the cached catalogue")
    return parser


def _run_refresh(url: str, sha256: str | None) -> int:
    try:
        manifest = asyncio.run(refresh_catalog(url, expected_sha256=sha256))
    except CatalogError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"cached {manifest.site_count} sites from {manifest.source}")
    print(f"sha256: {manifest.sha256}")
    return 0


def _run_info() -> int:
    cached = load_cached_catalog()
    if cached is None:
        print("no cached catalogue")
        return 0
    for key, value in asdict(cached[1]).items():
        print(f"{key}: {value}")
    return 0


def _run_reset() -> int:
    print("removed cached catalogue" if clear_cached_catalog() else "nothing to remove")
    return 0


def run(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "refresh":
        return _run_refresh(args.url, args.sha256)
    if args.command == "info":
        return _run_info()
    return _run_reset()


def main(argv: list[str] | None = None) -> None:
    raise SystemExit(run(argv))
