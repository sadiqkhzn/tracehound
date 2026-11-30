"""Per-domain pacing so one host is never hammered by parallel workers.

The scanner runs many workers against many hosts at once, but several sites can
live behind the same domain (or the same CDN). A single shared delay per domain
keeps the request rate polite without serialising the whole scan.
"""

from __future__ import annotations

import asyncio
import time


class DomainRateLimiter:
    """Spaces requests to each domain at least ``delay`` seconds apart.

    One lock per domain serialises only the bookkeeping, not the requests
    themselves, so unrelated domains never wait on each other.
    """

    def __init__(self, delay: float) -> None:
        self._delay = max(0.0, delay)
        self._next_allowed: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def acquire(self, domain: str) -> None:
        """Block until a request to ``domain`` is allowed, then reserve the slot."""
        if self._delay <= 0.0:
            return
        lock = self._locks.setdefault(domain, asyncio.Lock())
        async with lock:
            now = time.monotonic()
            earliest = self._next_allowed.get(domain, 0.0)
            wait = earliest - now
            if wait > 0.0:
                await asyncio.sleep(wait)
                now = time.monotonic()
            self._next_allowed[domain] = now + self._delay
