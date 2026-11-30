from __future__ import annotations

import asyncio

import pytest

from tracehound.engine.config import ScanConfig
from tracehound.engine.fetch import FetchResult
from tracehound.engine.models import SiteCheck, Verdict
from tracehound.engine.scanner import Scanner, build_profile_url

from conftest import FakeFetcher, make_result, not_found_html, profile_html


def test_build_profile_url() -> None:
    assert build_profile_url("https://h/{}", "a b") == "https://h/a%20b"
    assert build_profile_url("https://h", "x") == "https://h/x"


async def test_scan_mixes_verdicts() -> None:
    sites = {"a": "http://a/{}", "b": "http://b/{}"}
    responses = {
        "http://a/alice": make_result("http://a/alice", status=200, body=profile_html("alice")),
        "http://b/alice": make_result("http://b/alice", status=404, body=not_found_html()),
    }
    fetcher = FakeFetcher(responses)
    report = await Scanner(ScanConfig(), fetcher=fetcher).scan("alice", sites)
    verdicts = {check.site: check.verdict for check in report.checks}
    assert verdicts["a"] is Verdict.FOUND
    assert verdicts["b"] is Verdict.NOT_FOUND
    assert len(fetcher.calls) == 2


async def test_on_result_hook_is_called() -> None:
    collected: list[SiteCheck] = []
    scanner = Scanner(ScanConfig(), fetcher=FakeFetcher({}), on_result=collected.append)
    await scanner.scan("alice", {"x": "http://x/{}"})
    assert len(collected) == 1


async def test_fetch_error_becomes_error_verdict() -> None:
    responses = {"http://x/alice": make_result("http://x/alice", status=0, body="", error="boom")}
    report = await Scanner(ScanConfig(), fetcher=FakeFetcher(responses)).scan(
        "alice", {"x": "http://x/{}"}
    )
    assert report.checks[0].verdict is Verdict.ERROR
    assert report.checks[0].error == "boom"


async def test_short_username_rejected() -> None:
    with pytest.raises(ValueError, match="at least 2"):
        await Scanner(ScanConfig(), fetcher=FakeFetcher({})).scan("a", {})


async def test_empty_sites_give_empty_report() -> None:
    report = await Scanner(ScanConfig(), fetcher=FakeFetcher({})).scan("alice", {})
    assert report.checks == []
    assert report.summary()["found"] == 0


async def test_per_site_deadline_is_enforced() -> None:
    class SlowFetcher:
        async def __call__(self, url: str) -> FetchResult:
            await asyncio.sleep(3)
            return make_result(url)

    config = ScanConfig(retries=0, timeout=0.05, backoff_cap=0.0, jitter=0.0)
    report = await Scanner(config, fetcher=SlowFetcher()).scan("alice", {"s": "http://s/{}"})
    assert report.checks[0].verdict is Verdict.ERROR
    assert report.checks[0].error == "deadline"
