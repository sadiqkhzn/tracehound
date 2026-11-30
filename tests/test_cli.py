from __future__ import annotations

import pytest

from tracehound.engine.models import ScanReport, SiteCheck, Verdict
from tracehound.interfaces.cli.main import (
    _config_from_args,
    build_parser,
    render_table,
    run,
)


def _report() -> ScanReport:
    checks = [
        SiteCheck("github", "u1", "u1", Verdict.FOUND, 90, 200, 0.1, ["found"]),
        SiteCheck("reddit", "u2", "u2", Verdict.NOT_FOUND, 80, 404, 0.1, []),
    ]
    return ScanReport("alice", checks, 1.0)


def test_parser_defaults() -> None:
    args = build_parser().parse_args(["alice"])
    assert args.username == "alice"
    assert args.concurrency == 50


def test_config_from_args() -> None:
    args = build_parser().parse_args(["alice", "-c", "10", "--allow-private"])
    config = _config_from_args(args)
    assert config.concurrency == 10
    assert config.allow_private is True


def test_render_table_shows_found() -> None:
    out = render_table(_report(), only_found=False)
    assert "[+]" in out
    assert "1 found" in out


def test_render_only_found_hides_others() -> None:
    out = render_table(_report(), only_found=True)
    assert "[-]" not in out


def test_run_with_empty_catalogue(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("tracehound.interfaces.cli.main.load_effective_sites", lambda path=None: {})
    code = run(["alice"])
    assert code == 0
    assert "0 found" in capsys.readouterr().out


def test_run_rejects_short_username(capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch_target = "tracehound.interfaces.cli.main.load_effective_sites"
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(monkeypatch_target, lambda path=None: {})
        code = run(["a"])
    assert code == 2
    assert "at least 2" in capsys.readouterr().err
