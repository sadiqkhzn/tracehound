"""Load and validate site catalogues.

A catalogue is a JSON object ``{"sites": {name: url_template}}`` where each
template contains a ``{}`` placeholder for the username. Validation is strict so a
malformed entry is rejected loudly rather than silently producing broken URLs.
"""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path


class CatalogError(ValueError):
    """A catalogue file is missing, malformed, or has an invalid entry."""


def _validate(raw: object, source: str) -> dict[str, str]:
    if not isinstance(raw, dict) or "sites" not in raw:
        raise CatalogError(f"{source}: expected an object with a 'sites' key")
    sites = raw["sites"]
    if not isinstance(sites, dict):
        raise CatalogError(f"{source}: 'sites' must be an object")
    validated: dict[str, str] = {}
    for name, template in sites.items():
        if not isinstance(name, str) or not isinstance(template, str):
            raise CatalogError(f"{source}: site names and templates must be strings")
        if "{}" not in template:
            raise CatalogError(f"{source}: template for {name!r} has no '{{}}' placeholder")
        validated[name] = template
    return validated


def bootstrap_sites() -> dict[str, str]:
    """The curated catalogue shipped inside the package."""
    resource = resources.files("tracehound.catalog") / "data" / "sites.json"
    return _validate(json.loads(resource.read_text("utf-8")), "bootstrap catalogue")


def load_sites(path: Path | None = None) -> dict[str, str]:
    """The bootstrap catalogue, or a custom one loaded from ``path``."""
    if path is None:
        return bootstrap_sites()
    try:
        text = Path(path).read_text("utf-8")
    except OSError as exc:
        raise CatalogError(f"cannot read catalogue {path}: {exc}") from exc
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CatalogError(f"invalid JSON in {path}: {exc}") from exc
    return _validate(raw, str(path))


def load_effective_sites(
    path: Path | None = None, *, cache_dir: Path | None = None, include_cached: bool = True
) -> dict[str, str]:
    """The catalogue a scan should actually use.

    A custom ``path`` is returned as-is. Otherwise the bundled bootstrap is merged
    with any cached external catalogue (see :mod:`tracehound.catalog.refresh`), so
    a refreshed catalogue takes effect without a release.
    """
    base = load_sites(path)
    if path is not None or not include_cached:
        return base
    from .refresh import load_cached_catalog, merge_catalogs

    cached = load_cached_catalog(cache_dir)
    if cached is None:
        return base
    return merge_catalogs(base, cached[0])
