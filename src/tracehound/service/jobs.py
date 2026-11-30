"""In-process registry of scan jobs.

A scan can take seconds, so the API starts it as a background task and returns an
id to poll. ``JobStore`` holds the jobs, runs each one, and caps how many it keeps
so a long-lived server does not grow without bound. The scan itself is injected
(``scan_fn``), which keeps the store testable and leaves room for a distributed
backend later without changing the API layer.
"""

from __future__ import annotations

import asyncio
import uuid
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from ..engine.config import ScanConfig
from ..store import ResultStore, cache_key

#: Runs one scan and returns the report dict. Injected so the store never has a
#: hard dependency on the network.
ScanFn = Callable[[str, dict[str, str] | None, ScanConfig], Awaitable[dict[str, Any]]]


class JobState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    ERROR = "error"

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value


@dataclass
class Job:
    id: str
    username: str
    state: JobState
    created_at: str
    report: dict[str, Any] | None = None
    error: str | None = None
    cached: bool = False


async def _default_scan(
    username: str, sites: dict[str, str] | None, config: ScanConfig
) -> dict[str, Any]:
    from .. import api

    return await api.scan(username, sites=sites, config=config)


class JobStore:
    """Create, run and look up scan jobs, keeping at most ``max_jobs`` of them."""

    def __init__(
        self,
        scan_fn: ScanFn | None = None,
        *,
        max_jobs: int = 1000,
        cache: ResultStore | None = None,
        cache_ttl: float | None = None,
    ) -> None:
        self._scan_fn = scan_fn or _default_scan
        self._max_jobs = max_jobs
        self._cache = cache
        self._cache_ttl = cache_ttl
        self._jobs: OrderedDict[str, Job] = OrderedDict()
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._lock = asyncio.Lock()

    async def create(self, username: str, sites: dict[str, str] | None, config: ScanConfig) -> Job:
        job = Job(
            id=uuid.uuid4().hex,
            username=username,
            state=JobState.PENDING,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        async with self._lock:
            self._jobs[job.id] = job
            while len(self._jobs) > self._max_jobs:
                self._jobs.popitem(last=False)
        task = asyncio.create_task(self._run(job, username, sites, config))
        self._tasks[job.id] = task
        task.add_done_callback(lambda _t: self._tasks.pop(job.id, None))
        return job

    async def _run(
        self, job: Job, username: str, sites: dict[str, str] | None, config: ScanConfig
    ) -> None:
        job.state = JobState.RUNNING
        key = cache_key(username, sites)
        if self._cache is not None:
            hit = await self._cache_get(key)
            if hit is not None:
                job.report = hit
                job.cached = True
                job.state = JobState.DONE
                return
        try:
            report = await self._scan_fn(username, sites, config)
        except Exception as exc:  # noqa: BLE001 - surfaced to the caller as a failed job
            job.state = JobState.ERROR
            job.error = f"{type(exc).__name__}: {exc}"[:300]
            return
        job.report = report
        job.state = JobState.DONE
        if self._cache is not None:
            await self._cache_set(key, report)

    async def _cache_get(self, key: str) -> dict[str, Any] | None:
        assert self._cache is not None
        try:
            return await self._cache.get(key)
        except Exception:  # noqa: BLE001 - a cache miss must never fail a scan
            return None

    async def _cache_set(self, key: str, report: dict[str, Any]) -> None:
        assert self._cache is not None
        try:
            await self._cache.set(key, report, self._cache_ttl)
        except Exception:  # noqa: BLE001 - caching is best-effort
            return

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    async def wait(self, job_id: str) -> None:
        """Await a job's completion. No-op if it is already finished or unknown."""
        task = self._tasks.get(job_id)
        if task is not None:
            await task
