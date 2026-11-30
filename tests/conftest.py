"""Shared test fixtures: a fake fetcher and a local HTTP server.

The fake fetcher drives the pipeline deterministically with no sockets; the local
server exercises the real HTTP layer end to end without touching the internet.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from aiohttp import web
from aiohttp.test_utils import TestServer

from tracehound.engine.fetch import FetchResult


def profile_html(name: str) -> str:
    """HTML that looks like a populated profile for ``name``."""
    return (
        f"<html><head><title>{name}</title>"
        f"<meta property='og:type' content='profile'></head>"
        f"<body>followers following posts bio joined {name}</body></html>"
    )


def not_found_html() -> str:
    return "<html><head><title>404 Not Found</title></head><body>page not found</body></html>"


def make_result(url: str, *, status: int = 200, body: str = "", **kwargs: object) -> FetchResult:
    return FetchResult(url=url, final_url=url, status=status, body=body, elapsed=0.01, **kwargs)  # type: ignore[arg-type]


class FakeFetcher:
    """A :class:`Fetcher` that returns canned results and records its calls."""

    def __init__(self, responses: dict[str, FetchResult]) -> None:
        self._responses = responses
        self.calls: list[str] = []

    async def __call__(self, url: str) -> FetchResult:
        self.calls.append(url)
        return self._responses.get(url, make_result(url, status=404, body=not_found_html()))


async def _handler(request: web.Request) -> web.Response:
    path = request.path
    name = path.rstrip("/").rsplit("/", 1)[-1]
    if "notfound" in path:
        return web.Response(status=404, text=not_found_html(), content_type="text/html")
    if "slow" in path:
        import asyncio

        await asyncio.sleep(5)
        return web.Response(text="late")
    return web.Response(text=profile_html(name), content_type="text/html")


@pytest_asyncio.fixture
async def local_server() -> AsyncIterator[TestServer]:
    app = web.Application()
    app.router.add_get("/{tail:.*}", _handler)
    server = TestServer(app)
    await server.start_server()
    try:
        yield server
    finally:
        await server.close()


@pytest.fixture
def base_url(local_server: TestServer) -> str:
    return str(local_server.make_url("/")).rstrip("/")
