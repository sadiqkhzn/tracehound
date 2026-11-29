"""Stable programmatic API.

Other code should build on these functions, not on engine internals. They take
plain arguments and return plain dicts shaped like a saved JSON report, and never
print anything. Everything else in the package may change between releases.

    from tracehound import api

    sites = api.load_sites()
    report = await api.scan("someone", sites=sites)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .catalog import load_sites as _load_sites
from .engine.config import ScanConfig
from .engine.scanner import ResultHook, Scanner

__all__ = ["load_sites", "scan"]


def load_sites(path: Path | None = None) -> dict[str, str]:
    """The catalogue as ``{site: url_template}`` - bootstrap set, or from ``path``."""
    return _load_sites(path)


async def scan(
    username: str,
    *,
    sites: dict[str, str] | None = None,
    config: ScanConfig | None = None,
    on_result: ResultHook | None = None,
) -> dict[str, Any]:
    """Scan ``username`` and return the report as a plain dict.

    ``sites`` defaults to the bootstrap catalogue. ``on_result`` is called once
    per site as it completes, for progress reporting.
    """
    scanner = Scanner(config or ScanConfig(), on_result=on_result)
    report = await scanner.scan(username, sites if sites is not None else load_sites())
    return report.as_dict()
