"""The result-store protocol and the key a scan result is stored under."""

from __future__ import annotations

import hashlib
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ResultStore(Protocol):
    """A small async key/value cache for scan reports.

    Implementations must treat ``ttl`` as seconds-to-live (``None`` = no expiry)
    and return ``None`` for a missing or expired key.
    """

    async def get(self, key: str) -> dict[str, Any] | None: ...

    async def set(self, key: str, value: dict[str, Any], ttl: float | None = None) -> None: ...

    async def close(self) -> None: ...


def cache_key(username: str, sites: dict[str, str] | None) -> str:
    """A stable key for a scan of ``username`` against a specific catalogue.

    The catalogue is folded into the key so a result is only reused for the exact
    same set of sites; the default catalogue gets a fixed signature.
    """
    if sites is None:
        signature = "default"
    else:
        joined = "\n".join(sorted(f"{name}={template}" for name, template in sites.items()))
        signature = hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]
    return f"{username.strip().lower()}@{signature}"
