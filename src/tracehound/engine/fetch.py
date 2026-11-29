"""The single seam between the engine and the network.

Everything downstream of a :class:`FetchResult` is pure and deterministic, so the
scanner depends only on the :class:`Fetcher` protocol. The real implementation is
:class:`HttpFetcher`; tests inject a fake that returns canned results, exercising
the whole pipeline with no sockets.
"""

from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass, field
from typing import Protocol
from urllib.parse import urlparse

import aiohttp
from aiohttp.abc import AbstractResolver

from .config import MAX_HEADER_BYTES, ScanConfig
from .netguard import PublicOnlyResolver
from .ratelimit import DomainRateLimiter

#: How long a finished request's socket may sit idle in the pool. aiohttp's
#: default keeps one idle connection per host for 75s; a wide scan then holds
#: hundreds of sockets open at once and exhausts the process file-descriptor
#: limit. A short keep-alive bounds that at the cost of a little connection reuse.
KEEPALIVE_SECONDS = 10.0

#: Status codes worth retrying: transient server and rate-limit responses.
RETRYABLE_STATUS: frozenset[int] = frozenset({408, 429, 500, 502, 503, 504})


@dataclass(slots=True)
class FetchResult:
    """The outcome of fetching one URL. ``error`` is set iff the fetch failed."""

    url: str
    final_url: str
    status: int
    body: str
    elapsed: float
    headers: dict[str, str] = field(default_factory=dict)
    error: str | None = None
    redirects: int = 0

    @property
    def ok(self) -> bool:
        return self.error is None


class Fetcher(Protocol):
    """Anything that turns a URL into a :class:`FetchResult`."""

    async def __call__(self, url: str) -> FetchResult: ...


async def read_capped(response: aiohttp.ClientResponse, limit: int) -> bytes:
    """Read up to ``limit`` bytes, looping until the cap or end of stream.

    ``StreamReader.read(n)`` returns *up to* ``n`` bytes - whatever has arrived so
    far - not exactly ``n``. A single call therefore yields a random-length prefix
    and silently drops content past it, so features would be computed from a
    different slice of the page on each run. Looping removes that nondeterminism.
    """
    chunks: list[bytes] = []
    remaining = limit
    while remaining > 0:
        chunk = await response.content.read(remaining)
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def build_connector(config: ScanConfig, resolver: AbstractResolver | None) -> aiohttp.TCPConnector:
    """A bounded TCP connector, optionally pinned to a public-only resolver."""
    kwargs: dict[str, object] = {
        "limit": max(1, config.concurrency),
        "keepalive_timeout": KEEPALIVE_SECONDS,
    }
    if resolver is not None:
        kwargs["resolver"] = resolver
    return aiohttp.TCPConnector(**kwargs)  # type: ignore[arg-type]


def build_session(config: ScanConfig) -> aiohttp.ClientSession:
    """Build the HTTP session used for a scan.

    The public-only resolver is installed on the connector unless private
    addresses are explicitly allowed or a proxy is in use (the proxy resolves).
    The header-size limits are raised because some real sites exceed aiohttp's
    default and would otherwise fail the fetch outright.
    """
    use_guard = not config.allow_private and not config.proxy
    resolver: AbstractResolver | None = PublicOnlyResolver() if use_guard else None
    return aiohttp.ClientSession(
        headers=config.headers(),
        connector=build_connector(config, resolver),
        max_line_size=MAX_HEADER_BYTES,
        max_field_size=MAX_HEADER_BYTES,
    )


class HttpFetcher:
    """Fetch a URL over HTTP with retry, capped backoff and per-domain pacing."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        config: ScanConfig,
        rate_limiter: DomainRateLimiter,
    ) -> None:
        self._session = session
        self._config = config
        self._rate_limiter = rate_limiter

    async def __call__(self, url: str) -> FetchResult:
        config = self._config
        domain = urlparse(url).netloc
        proxy = (
            config.proxy
            if config.proxy and config.proxy.startswith(("http://", "https://"))
            else None
        )
        last_error: str | None = None
        last_status = 0

        for attempt in range(config.retries + 1):
            await self._rate_limiter.acquire(domain)
            start = time.monotonic()
            try:
                async with self._session.get(
                    url,
                    timeout=aiohttp.ClientTimeout(total=config.timeout),
                    allow_redirects=True,
                    proxy=proxy,
                ) as response:
                    raw = await read_capped(response, config.max_body_bytes)
                    body = raw.decode(response.charset or "utf-8", errors="replace")
                    elapsed = time.monotonic() - start
                    last_status = response.status
                    if response.status in RETRYABLE_STATUS and attempt < config.retries:
                        last_error = f"HTTP {response.status}"
                        await self._sleep_backoff(attempt)
                        continue
                    return FetchResult(
                        url=url,
                        final_url=str(response.url),
                        status=response.status,
                        body=body,
                        elapsed=elapsed,
                        headers=dict(response.headers),
                        redirects=len(response.history),
                    )
            except asyncio.TimeoutError:
                last_error, last_status = "timeout", 408
            except aiohttp.ClientError as exc:
                last_error = f"{type(exc).__name__}: {exc}"[:200]
            except OSError as exc:
                last_error = str(exc)

            if attempt < config.retries:
                await self._sleep_backoff(attempt)

        return FetchResult(
            url=url,
            final_url=url,
            status=last_status,
            body="",
            elapsed=0.0,
            error=last_error or "fetch failed",
        )

    async def _sleep_backoff(self, attempt: int) -> None:
        config = self._config
        backoff = min(config.backoff_base * (2**attempt), config.backoff_cap)
        await asyncio.sleep(backoff + random.uniform(0.0, config.jitter))
