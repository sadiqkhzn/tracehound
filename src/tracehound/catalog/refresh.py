"""Fetch, verify and cache a site catalogue from outside the package.

The bundled catalogue is deliberately small. A larger, community-maintained one
can be fetched at runtime, checked against an expected SHA-256, validated with the
same rules as any catalogue, and cached on disk so later runs use it without a
release. The network fetch is injectable, so every step but the socket itself is
tested deterministically. Fetching reuses the engine's public-only connector, so
a catalogue URL cannot steer the request at private infrastructure.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .loader import CatalogError, _validate

#: Fetches the raw bytes at a URL. Injected so the module never needs a socket in
#: tests.
FetchBytes = Callable[[str], Awaitable[bytes]]

_CATALOG_FILE = "catalog.json"
_MANIFEST_FILE = "catalog.manifest.json"
_MAX_CATALOG_BYTES = 20_000_000


class ChecksumError(CatalogError):
    """A fetched catalogue did not match the expected checksum."""


@dataclass(frozen=True)
class CatalogManifest:
    source: str
    sha256: str
    site_count: int
    fetched_at: str


def default_cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "tracehound"


def verify_checksum(raw: bytes, expected: str | None) -> str:
    """Return the SHA-256 of ``raw``; raise if ``expected`` is given and differs."""
    digest = hashlib.sha256(raw).hexdigest()
    if expected is not None and digest.lower() != expected.strip().lower():
        raise ChecksumError(f"checksum mismatch: expected {expected}, got {digest}")
    return digest


def parse_catalog_bytes(raw: bytes, source: str) -> dict[str, str]:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CatalogError(f"invalid catalogue from {source}: {exc}") from exc
    return _validate(data, source)


def merge_catalogs(base: dict[str, str], extra: dict[str, str]) -> dict[str, str]:
    """Combine two catalogues; ``extra`` wins on a name conflict."""
    return {**base, **extra}


async def _default_fetch(url: str) -> bytes:  # pragma: no cover - exercises the network
    import aiohttp

    from ..engine.config import ScanConfig
    from ..engine.fetch import build_session, read_capped

    if not url.lower().startswith(("http://", "https://")):
        raise CatalogError("catalogue URL must be http(s)")
    async with (
        build_session(ScanConfig()) as session,
        session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as response,
    ):
        if response.status != 200:
            raise CatalogError(f"catalogue fetch failed: HTTP {response.status}")
        return await read_capped(response, _MAX_CATALOG_BYTES)


async def fetch_catalog(
    url: str,
    *,
    expected_sha256: str | None = None,
    fetch: FetchBytes | None = None,
) -> tuple[dict[str, str], CatalogManifest]:
    """Fetch and validate a catalogue, returning the sites and a manifest."""
    raw = await (fetch or _default_fetch)(url)
    digest = verify_checksum(raw, expected_sha256)
    sites = parse_catalog_bytes(raw, url)
    manifest = CatalogManifest(
        source=url,
        sha256=digest,
        site_count=len(sites),
        fetched_at=datetime.now(timezone.utc).isoformat(),
    )
    return sites, manifest


def save_cached_catalog(
    sites: dict[str, str], manifest: CatalogManifest, cache_dir: Path | None = None
) -> Path:
    directory = cache_dir or default_cache_dir()
    directory.mkdir(parents=True, exist_ok=True)
    catalog_path = directory / _CATALOG_FILE
    catalog_path.write_text(
        json.dumps({"schema_version": 1, "sites": sites}, indent=2), encoding="utf-8"
    )
    (directory / _MANIFEST_FILE).write_text(
        json.dumps(asdict(manifest), indent=2), encoding="utf-8"
    )
    return catalog_path


def load_cached_catalog(
    cache_dir: Path | None = None,
) -> tuple[dict[str, str], CatalogManifest] | None:
    """The cached catalogue and its manifest, or ``None`` if nothing is cached."""
    directory = cache_dir or default_cache_dir()
    catalog_path = directory / _CATALOG_FILE
    manifest_path = directory / _MANIFEST_FILE
    if not catalog_path.is_file() or not manifest_path.is_file():
        return None
    sites = _validate(json.loads(catalog_path.read_text("utf-8")), str(catalog_path))
    manifest = CatalogManifest(**json.loads(manifest_path.read_text("utf-8")))
    return sites, manifest


def clear_cached_catalog(cache_dir: Path | None = None) -> bool:
    """Delete the cached catalogue. Returns whether anything was removed."""
    directory = cache_dir or default_cache_dir()
    removed = False
    for name in (_CATALOG_FILE, _MANIFEST_FILE):
        path = directory / name
        if path.is_file():
            path.unlink()
            removed = True
    return removed


async def refresh_catalog(
    url: str,
    *,
    expected_sha256: str | None = None,
    fetch: FetchBytes | None = None,
    cache_dir: Path | None = None,
) -> CatalogManifest:
    """Fetch, validate and cache a catalogue; return its manifest."""
    sites, manifest = await fetch_catalog(url, expected_sha256=expected_sha256, fetch=fetch)
    save_cached_catalog(sites, manifest, cache_dir)
    return manifest
