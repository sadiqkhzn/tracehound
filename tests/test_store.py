from __future__ import annotations

from pathlib import Path

from tracehound.store import MemoryResultStore, SqliteResultStore, cache_key
from tracehound.store.base import ResultStore


def test_cache_key_folds_in_catalogue() -> None:
    assert cache_key("Alice", None) == "alice@default"
    a = cache_key("bob", {"x": "https://x/{}"})
    b = cache_key("bob", {"x": "https://x/{}"})
    c = cache_key("bob", {"y": "https://y/{}"})
    assert a == b
    assert a != c
    assert a.startswith("bob@")


async def test_memory_set_and_get() -> None:
    store = MemoryResultStore()
    await store.set("k", {"x": 1})
    assert await store.get("k") == {"x": 1}
    assert await store.get("missing") is None


async def test_memory_ttl_expiry() -> None:
    store = MemoryResultStore()
    await store.set("k", {"x": 1}, ttl=-1)
    assert await store.get("k") is None


async def test_memory_lru_eviction() -> None:
    store = MemoryResultStore(max_entries=2)
    await store.set("a", {"n": 1})
    await store.set("b", {"n": 2})
    await store.set("c", {"n": 3})
    assert await store.get("a") is None
    assert await store.get("c") == {"n": 3}


def test_memory_satisfies_protocol() -> None:
    assert isinstance(MemoryResultStore(), ResultStore)


async def test_sqlite_set_and_get(tmp_path: Path) -> None:
    store = SqliteResultStore(tmp_path / "cache.db")
    await store.set("k", {"x": 1})
    assert await store.get("k") == {"x": 1}
    assert await store.get("missing") is None
    await store.close()


async def test_sqlite_persists_across_connections(tmp_path: Path) -> None:
    path = tmp_path / "cache.db"
    writer = SqliteResultStore(path)
    await writer.set("k", {"shared": True})
    await writer.close()
    reader = SqliteResultStore(path)
    assert await reader.get("k") == {"shared": True}
    await reader.close()


async def test_sqlite_ttl_expiry(tmp_path: Path) -> None:
    store = SqliteResultStore(tmp_path / "cache.db")
    await store.set("k", {"x": 1}, ttl=-1)
    assert await store.get("k") is None
    await store.close()
