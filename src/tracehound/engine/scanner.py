"""Coordinate the scan: fan a username out across sites, collect verdicts.

A bounded pool of workers drains a queue of sites, each fetching one URL and
scoring it. The network lives behind the injected :class:`Fetcher`, so the whole
coordinator is testable without sockets. A per-site deadline guarantees one
unresponsive host can never hold the scan open.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from urllib.parse import quote

from .config import ScanConfig
from .detector import HeuristicDetector
from .features import FeatureExtractor
from .fetch import Fetcher, HttpFetcher, build_session
from .models import ScanReport, SiteCheck, Verdict
from .ratelimit import DomainRateLimiter

#: Called once per site as it completes. Sync or async; failures are swallowed so
#: a progress hook can never break a scan.
ResultHook = Callable[[SiteCheck], "Awaitable[None] | None"]


def build_profile_url(template: str, username: str) -> str:
    """Substitute a percent-encoded username into a site URL template."""
    encoded = quote(username, safe="")
    if "{}" in template:
        return template.replace("{}", encoded)
    return f"{template.rstrip('/')}/{encoded}"


class Scanner:
    """Run one username against a set of ``{site: url_template}`` entries."""

    def __init__(
        self,
        config: ScanConfig,
        *,
        extractor: FeatureExtractor | None = None,
        detector: HeuristicDetector | None = None,
        fetcher: Fetcher | None = None,
        on_result: ResultHook | None = None,
    ) -> None:
        self._config = config
        self._extractor = extractor or FeatureExtractor()
        self._detector = detector or HeuristicDetector()
        self._fetcher = fetcher
        self._on_result = on_result

    async def scan(self, username: str, sites: dict[str, str]) -> ScanReport:
        username = username.strip()
        if len(username) < 2:
            raise ValueError("username must be at least 2 characters")

        start = time.monotonic()
        if self._fetcher is not None:
            checks = await self._run(self._fetcher, username, sites)
        else:
            async with build_session(self._config) as session:
                fetcher = HttpFetcher(
                    session, self._config, DomainRateLimiter(self._config.per_domain_delay)
                )
                checks = await self._run(fetcher, username, sites)

        checks.sort(key=lambda c: c.site)
        return ScanReport(username=username, checks=checks, elapsed=time.monotonic() - start)

    async def _run(self, fetcher: Fetcher, username: str, sites: dict[str, str]) -> list[SiteCheck]:
        if not sites:
            return []
        queue: asyncio.Queue[tuple[str, str]] = asyncio.Queue()
        for site, template in sites.items():
            queue.put_nowait((site, template))

        checks: list[SiteCheck] = []
        worker_count = max(1, min(self._config.concurrency, len(sites)))
        workers = [
            asyncio.create_task(self._worker(queue, fetcher, username, checks))
            for _ in range(worker_count)
        ]
        try:
            await queue.join()
        finally:
            for worker in workers:
                worker.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
        return checks

    async def _worker(
        self,
        queue: asyncio.Queue[tuple[str, str]],
        fetcher: Fetcher,
        username: str,
        checks: list[SiteCheck],
    ) -> None:
        while True:
            try:
                site, template = await queue.get()
            except asyncio.CancelledError:
                return
            try:
                check = await asyncio.wait_for(
                    self._check_site(fetcher, site, template, username),
                    timeout=self._site_deadline(),
                )
            except asyncio.TimeoutError:
                url = build_profile_url(template, username)
                check = SiteCheck(
                    site=site,
                    url=url,
                    final_url=url,
                    verdict=Verdict.ERROR,
                    confidence=0,
                    status_code=0,
                    elapsed=0.0,
                    evidence=["exceeded per-site deadline"],
                    error="deadline",
                )
            except Exception as exc:  # noqa: BLE001 - one site must never kill the scan
                url = build_profile_url(template, username)
                check = SiteCheck(
                    site=site,
                    url=url,
                    final_url=url,
                    verdict=Verdict.ERROR,
                    confidence=0,
                    status_code=0,
                    elapsed=0.0,
                    evidence=["unexpected error"],
                    error=f"{type(exc).__name__}: {exc}"[:200],
                )
            checks.append(check)
            await self._emit(check)
            queue.task_done()

    async def _check_site(
        self, fetcher: Fetcher, site: str, template: str, username: str
    ) -> SiteCheck:
        url = build_profile_url(template, username)
        result = await fetcher(url)
        if not result.ok:
            return SiteCheck(
                site=site,
                url=url,
                final_url=result.final_url,
                verdict=Verdict.ERROR,
                confidence=0,
                status_code=result.status,
                elapsed=result.elapsed,
                evidence=[f"fetch failed: {result.error}"],
                error=result.error,
            )
        page = self._extractor.extract(result, username)
        detection = self._detector.predict(page)
        return SiteCheck(
            site=site,
            url=url,
            final_url=result.final_url,
            verdict=detection.verdict,
            confidence=detection.confidence,
            status_code=result.status,
            elapsed=result.elapsed,
            evidence=detection.evidence,
        )

    async def _emit(self, check: SiteCheck) -> None:
        if self._on_result is None:
            return
        try:
            outcome = self._on_result(check)
            if asyncio.iscoroutine(outcome):
                await outcome
        except Exception:  # noqa: BLE001 - a progress hook must never break a scan
            pass

    def _site_deadline(self) -> float:
        config = self._config
        budget = (config.retries + 1) * (config.timeout + config.backoff_cap + config.jitter)
        return budget * 1.5 + 1.0
