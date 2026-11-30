"""SQLite-backed result cache that several workers can share through one file.

The standard-library ``sqlite3`` driver is synchronous, so each call runs in a
worker thread and a lock serialises access to the single connection. Expiry uses
wall-clock time because the cache outlives the process that wrote it.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import time
from pathlib import Path
from typing import Any

_SCHEMA = "CREATE TABLE IF NOT EXISTS results (key TEXT PRIMARY KEY, expires REAL, value TEXT)"
_UPSERT = (
    "INSERT INTO results (key, expires, value) VALUES (?, ?, ?) "
    "ON CONFLICT(key) DO UPDATE SET expires = excluded.expires, value = excluded.value"
)


class SqliteResultStore:
    """A persistent result cache. ``path=':memory:'`` keeps it in RAM (per connection)."""

    def __init__(self, path: Path | str = ":memory:") -> None:
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.execute(_SCHEMA)
        self._conn.commit()
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> dict[str, Any] | None:
        async with self._lock:
            row = await asyncio.to_thread(self._fetch, key)
            if row is None:
                return None
            expires, value = row
            if expires is not None and expires < time.time():
                await asyncio.to_thread(self._delete, key)
                return None
        parsed: dict[str, Any] = json.loads(value)
        return parsed

    async def set(self, key: str, value: dict[str, Any], ttl: float | None = None) -> None:
        expires = time.time() + ttl if ttl is not None else None
        payload = json.dumps(value)
        async with self._lock:
            await asyncio.to_thread(self._upsert, key, expires, payload)

    async def close(self) -> None:
        async with self._lock:
            await asyncio.to_thread(self._conn.close)

    def _fetch(self, key: str) -> tuple[float | None, str] | None:
        cursor = self._conn.execute("SELECT expires, value FROM results WHERE key = ?", (key,))
        row = cursor.fetchone()
        return (row[0], row[1]) if row is not None else None

    def _delete(self, key: str) -> None:
        self._conn.execute("DELETE FROM results WHERE key = ?", (key,))
        self._conn.commit()

    def _upsert(self, key: str, expires: float | None, payload: str) -> None:
        self._conn.execute(_UPSERT, (key, expires, payload))
        self._conn.commit()
