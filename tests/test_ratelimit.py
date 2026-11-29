from __future__ import annotations

import time

from tracehound.engine.ratelimit import DomainRateLimiter


async def test_zero_delay_is_instant() -> None:
    limiter = DomainRateLimiter(0.0)
    start = time.monotonic()
    await limiter.acquire("example.com")
    await limiter.acquire("example.com")
    assert time.monotonic() - start < 0.02


async def test_same_domain_is_spaced() -> None:
    limiter = DomainRateLimiter(0.05)
    start = time.monotonic()
    await limiter.acquire("example.com")
    await limiter.acquire("example.com")
    assert time.monotonic() - start >= 0.04


async def test_different_domains_are_independent() -> None:
    limiter = DomainRateLimiter(0.05)
    await limiter.acquire("a.example")
    start = time.monotonic()
    await limiter.acquire("b.example")
    assert time.monotonic() - start < 0.04
