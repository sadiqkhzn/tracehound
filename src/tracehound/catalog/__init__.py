"""The site catalogue: where a username might have a profile.

The engine takes a plain ``{site: url_template}`` map, so the catalogue is just
data plus a loader. A small, hand-picked bootstrap set ships with the package; a
larger, externally maintained catalogue is a later addition that reuses this
exact shape.
"""

from .loader import bootstrap_sites, load_effective_sites, load_sites
from .refresh import (
    CatalogManifest,
    clear_cached_catalog,
    fetch_catalog,
    load_cached_catalog,
    merge_catalogs,
    refresh_catalog,
)

__all__ = [
    "CatalogManifest",
    "bootstrap_sites",
    "clear_cached_catalog",
    "fetch_catalog",
    "load_cached_catalog",
    "load_effective_sites",
    "load_sites",
    "merge_catalogs",
    "refresh_catalog",
]
