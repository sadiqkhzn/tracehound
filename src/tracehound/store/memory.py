"""In-process result cache: fast, bounded, and lost on restart."""

from __future__ import annotations

import time
from collections import OrderedDict
from typing import Any


class MemoryResultStore:
    """An LRU-bounded cache with per-entry TTL, for a single process."""

    def __init__(self, max_entries: int = 1000) -> None:
        self._max_entries = max_entries
        self._data: OrderedDict[str, tuple[float | None, dict[str, Any]]] = OrderedDict()

    async def get(self, key: str) -> dict[str, Any] | None:
        entry = self._data.get(key)
        if entry is None:
            return None
        expires, value = entry
        if expires is not None and expires < time.monotonic():
            del self._data[key]
            return None
        self._data.move_to_end(key)
        return value

    async def set(self, key: str, value: dict[str, Any], ttl: float | None = None) -> None:
        expires = time.monotonic() + ttl if ttl is not None else None
        self._data[key] = (expires, value)
        self._data.move_to_end(key)
        while len(self._data) > self._max_entries:
            self._data.popitem(last=False)

    async def close(self) -> None:
        self._data.clear()
