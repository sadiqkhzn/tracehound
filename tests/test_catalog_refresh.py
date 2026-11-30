from __future__ import annotations

import hashlib
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest

from tracehound.catalog import (
    clear_cached_catalog,
    fetch_catalog,
    load_cached_catalog,
    load_effective_sites,
    merge_catalogs,
    refresh_catalog,
)
from tracehound.catalog.loader import CatalogError
from tracehound.catalog.refresh import (
    CatalogManifest,
    ChecksumError,
    parse_catalog_bytes,
    save_cached_catalog,
    verify_checksum,
)

_CATALOG = b'{"sites": {"extra": "https://extra/{}", "github": "https://ext-github/{}"}}'


def _fetch(raw: bytes) -> Callable[[str], Awaitable[bytes]]:
    async def fetch(url: str) -> bytes:
        return raw

    return fetch


def test_verify_checksum_accepts_match() -> None:
    digest = hashlib.sha256(_CATALOG).hexdigest()
    assert verify_checksum(_CATALOG, digest) == digest
    assert verify_checksum(_CATALOG, None) == digest


def test_verify_checksum_rejects_mismatch() -> None:
    with pytest.raises(ChecksumError):
        verify_checksum(_CATALOG, "deadbeef")


def test_parse_rejects_bad_json() -> None:
    with pytest.raises(CatalogError):
        parse_catalog_bytes(b"{not json", "test")


def test_parse_rejects_bad_schema() -> None:
    with pytest.raises(CatalogError):
        parse_catalog_bytes(b'{"sites": {"x": "no-placeholder"}}', "test")


def test_merge_prefers_extra() -> None:
    assert merge_catalogs({"a": "1", "b": "2"}, {"b": "3", "c": "4"}) == {
        "a": "1",
        "b": "3",
        "c": "4",
    }


async def test_fetch_catalog_builds_manifest() -> None:
    sites, manifest = await fetch_catalog("https://x/cat.json", fetch=_fetch(_CATALOG))
    assert "extra" in sites
    assert manifest.site_count == 2
    assert manifest.source == "https://x/cat.json"


async def test_fetch_catalog_enforces_checksum() -> None:
    with pytest.raises(ChecksumError):
        await fetch_catalog("https://x/cat.json", expected_sha256="00", fetch=_fetch(_CATALOG))


async def test_refresh_then_load_roundtrip(tmp_path: Path) -> None:
    manifest = await refresh_catalog(
        "https://x/cat.json", fetch=_fetch(_CATALOG), cache_dir=tmp_path
    )
    cached = load_cached_catalog(tmp_path)
    assert cached is not None
    sites, loaded = cached
    assert sites["extra"] == "https://extra/{}"
    assert loaded.sha256 == manifest.sha256


def test_load_cached_none_when_empty(tmp_path: Path) -> None:
    assert load_cached_catalog(tmp_path) is None


def test_clear_cached(tmp_path: Path) -> None:
    save_cached_catalog({"x": "https://x/{}"}, CatalogManifest("s", "d", 1, "t"), tmp_path)
    assert clear_cached_catalog(tmp_path) is True
    assert clear_cached_catalog(tmp_path) is False


def test_effective_sites_is_bootstrap_without_cache(tmp_path: Path) -> None:
    sites = load_effective_sites(cache_dir=tmp_path)
    assert "github" in sites
    assert "extra" not in sites


async def test_effective_sites_merges_cache(tmp_path: Path) -> None:
    await refresh_catalog("https://x/cat.json", fetch=_fetch(_CATALOG), cache_dir=tmp_path)
    sites = load_effective_sites(cache_dir=tmp_path)
    assert "extra" in sites
    assert sites["github"] == "https://ext-github/{}"
    assert "reddit" in sites


def test_effective_sites_custom_path_ignores_cache(tmp_path: Path) -> None:
    custom = tmp_path / "custom.json"
    custom.write_text('{"sites": {"only": "https://only/{}"}}')
    assert load_effective_sites(custom, cache_dir=tmp_path) == {"only": "https://only/{}"}
