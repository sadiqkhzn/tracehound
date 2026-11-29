from __future__ import annotations

import json
from pathlib import Path

import pytest

from tracehound.engine.models import ScanReport, SiteCheck, Verdict
from tracehound.report import ReportExporter, report_to_json
from tracehound.report.exporter import report_to_csv


def _report() -> ScanReport:
    checks = [
        SiteCheck("github", "u1", "u1", Verdict.FOUND, 90, 200, 0.1, ["profile phrases"]),
        SiteCheck("reddit", "u2", "u2", Verdict.NOT_FOUND, 80, 404, 0.1, ["HTTP 404"]),
    ]
    return ScanReport("alice", checks, 1.0)


def test_json_is_valid_and_shaped() -> None:
    data = json.loads(report_to_json(_report()))
    assert data["username"] == "alice"
    assert data["summary"]["found"] == 1
    assert data["results"][0]["site"] == "github"


def test_csv_has_header_and_rows() -> None:
    text = report_to_csv(_report())
    assert text.splitlines()[0] == "site,verdict,confidence,status_code,url,evidence"
    assert "github" in text


def test_write_creates_files(tmp_path: Path) -> None:
    written = ReportExporter(tmp_path).write(_report(), ["json", "csv"])
    assert written["json"].exists()
    assert written["csv"].exists()


def test_unknown_format_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown format"):
        ReportExporter(tmp_path).write(_report(), ["pdf"])
