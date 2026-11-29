"""Write scan reports as JSON and CSV.

The JSON form is the canonical one - the same shape :meth:`ScanReport.as_dict`
produces and the programmatic API returns - so anything built on a saved report
and anything built on a live scan see identical data.
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from ..engine.models import ScanReport

VALID_FORMATS: frozenset[str] = frozenset({"json", "csv"})


def report_to_json(report: ScanReport) -> str:
    """The report as a pretty-printed JSON string."""
    return json.dumps(report.as_dict(), indent=2, ensure_ascii=False)


def report_to_csv(report: ScanReport) -> str:
    """One row per site check, with the evidence joined into a single column."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["site", "verdict", "confidence", "status_code", "url", "evidence"])
    for check in report.checks:
        writer.writerow(
            [
                check.site,
                check.verdict.value,
                check.confidence,
                check.status_code,
                check.final_url,
                "; ".join(check.evidence),
            ]
        )
    return buffer.getvalue()


class ReportExporter:
    """Write a report to ``output_dir`` in one or more formats."""

    def __init__(self, output_dir: Path) -> None:
        self._output_dir = Path(output_dir)

    def write(self, report: ScanReport, formats: list[str]) -> dict[str, Path]:
        unknown = set(formats) - VALID_FORMATS
        if unknown:
            raise ValueError(f"unknown format(s): {', '.join(sorted(unknown))}")
        self._output_dir.mkdir(parents=True, exist_ok=True)
        written: dict[str, Path] = {}
        renderers = {"json": report_to_json, "csv": report_to_csv}
        for fmt in formats:
            path = self._output_dir / f"{report.username}.{fmt}"
            path.write_text(renderers[fmt](report), encoding="utf-8")
            written[fmt] = path
        return written
