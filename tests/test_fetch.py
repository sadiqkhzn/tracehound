from __future__ import annotations

from aiohttp.test_utils import TestServer

from tracehound.engine.config import ScanConfig
from tracehound.engine.fetch import HttpFetcher, build_session, read_capped
from tracehound.engine.ratelimit import DomainRateLimiter


class _Stream:
    def __init__(self, data: bytes, chunk: int) -> None:
        self._data = data
        self._chunk = chunk
        self._pos = 0

    async def read(self, n: int) -> bytes:
        if self._pos >= len(self._data):
            return b""
        piece = self._data[self._pos : self._pos + min(n, self._chunk)]
        self._pos += len(piece)
        return piece


class _Response:
    def __init__(self, stream: _Stream) -> None:
        self.content = stream


async def test_read_capped_assembles_short_reads() -> None:
    response = _Response(_Stream(b"x" * 100, 7))
    out = await read_capped(response, 100)  # type: ignore[arg-type]
    assert out == b"x" * 100


async def test_read_capped_respects_limit() -> None:
    response = _Response(_Stream(b"y" * 100, 7))
    out = await read_capped(response, 10)  # type: ignore[arg-type]
    assert len(out) == 10


async def test_http_fetcher_found(base_url: str) -> None:
    config = ScanConfig(allow_private=True, retries=0)
    async with build_session(config) as session:
        fetcher = HttpFetcher(session, config, DomainRateLimiter(0.0))
        result = await fetcher(f"{base_url}/found/alice")
    assert result.ok
    assert result.status == 200
    assert "alice" in result.body


async def test_http_fetcher_404_is_not_an_error(base_url: str) -> None:
    config = ScanConfig(allow_private=True, retries=0)
    async with build_session(config) as session:
        fetcher = HttpFetcher(session, config, DomainRateLimiter(0.0))
        result = await fetcher(f"{base_url}/notfound/bob")
    assert result.ok
    assert result.status == 404


async def test_http_fetcher_timeout(local_server: TestServer) -> None:
    config = ScanConfig(allow_private=True, retries=0, timeout=0.2)
    url = str(local_server.make_url("/slow/x"))
    async with build_session(config) as session:
        fetcher = HttpFetcher(session, config, DomainRateLimiter(0.0))
        result = await fetcher(url)
    assert not result.ok
    assert result.status == 408
