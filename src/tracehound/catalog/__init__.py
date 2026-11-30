"""The site catalogue: where a username might have a profile.

The engine takes a plain ``{site: url_template}`` map, so the catalogue is just
data plus a loader. A small, hand-picked bootstrap set ships with the package; a
larger, externally maintained catalogue is a later addition that reuses this
exact shape.
"""

from .loader import bootstrap_sites, load_sites

__all__ = ["bootstrap_sites", "load_sites"]
