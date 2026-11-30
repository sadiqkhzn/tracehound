"""Pluggable result cache so a scan can be served from a prior run.

A scan is expensive and its answer is stable for a while, so repeating the same
one is wasteful. :class:`ResultStore` is the seam: an in-memory default for a
single process, a SQLite-backed store that several workers can share through one
file, and room for a Redis adapter behind the same three methods.
"""

from .base import ResultStore, cache_key
from .memory import MemoryResultStore
from .sqlite import SqliteResultStore

__all__ = ["MemoryResultStore", "ResultStore", "SqliteResultStore", "cache_key"]
