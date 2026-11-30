from __future__ import annotations

from pathlib import Path

import pytest

from tracehound.catalog import bootstrap_sites, load_sites
from tracehound.catalog.loader import CatalogError


def test_bootstrap_loads_and_has_placeholders() -> None:
    sites = bootstrap_sites()
    assert "github" in sites
    assert all("{}" in template for template in sites.values())


def test_load_custom_catalogue(tmp_path: Path) -> None:
    path = tmp_path / "sites.json"
    path.write_text('{"sites": {"x": "https://x/{}"}}')
    assert load_sites(path) == {"x": "https://x/{}"}


def test_missing_placeholder_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "sites.json"
    path.write_text('{"sites": {"x": "https://x/profile"}}')
    with pytest.raises(CatalogError, match="placeholder"):
        load_sites(path)


def test_invalid_json_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "sites.json"
    path.write_text("{not json")
    with pytest.raises(CatalogError, match="invalid JSON"):
        load_sites(path)


def test_wrong_shape_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "sites.json"
    path.write_text('{"nope": 1}')
    with pytest.raises(CatalogError, match="sites"):
        load_sites(path)


def test_missing_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(CatalogError, match="cannot read"):
        load_sites(tmp_path / "absent.json")
