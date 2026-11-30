from __future__ import annotations

from pathlib import Path

import pytest

from tracehound.catalog.refresh import CatalogManifest, save_cached_catalog
from tracehound.interfaces.catalog_cli import build_parser, run


def test_parser_requires_a_command() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args([])


def test_info_without_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert run(["info"]) == 0
    assert "no cached catalogue" in capsys.readouterr().out


def test_reset_without_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert run(["reset"]) == 0
    assert "nothing to remove" in capsys.readouterr().out


def test_info_and_reset_with_cache(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    save_cached_catalog(
        {"x": "https://x/{}"},
        CatalogManifest("https://src/cat.json", "abc123", 1, "2026-11-30T00:00:00+00:00"),
        tmp_path / "tracehound",
    )
    assert run(["info"]) == 0
    info = capsys.readouterr().out
    assert "https://src/cat.json" in info
    assert "site_count: 1" in info
    assert run(["reset"]) == 0
    assert "removed cached catalogue" in capsys.readouterr().out
