from __future__ import annotations

from typing import Any

from tracehound.engine.config import ScanConfig
from tracehound.service.jobs import JobState, JobStore
from tracehound.store import MemoryResultStore


async def _ok_scan(
    username: str, sites: dict[str, str] | None, config: ScanConfig
) -> dict[str, Any]:
    return {"username": username, "summary": {"found": 1}, "results": []}


async def _boom_scan(
    username: str, sites: dict[str, str] | None, config: ScanConfig
) -> dict[str, Any]:
    raise RuntimeError("scan blew up")


async def test_job_runs_to_done() -> None:
    store = JobStore(scan_fn=_ok_scan)
    job = await store.create("alice", None, ScanConfig())
    await store.wait(job.id)
    done = store.get(job.id)
    assert done is not None
    assert done.state is JobState.DONE
    assert done.report == {"username": "alice", "summary": {"found": 1}, "results": []}


async def test_job_failure_is_captured() -> None:
    store = JobStore(scan_fn=_boom_scan)
    job = await store.create("alice", None, ScanConfig())
    await store.wait(job.id)
    done = store.get(job.id)
    assert done is not None
    assert done.state is JobState.ERROR
    assert "scan blew up" in (done.error or "")


async def test_unknown_job_is_none() -> None:
    assert JobStore(scan_fn=_ok_scan).get("missing") is None


async def test_repeat_scan_is_served_from_cache() -> None:
    calls: list[str] = []

    async def counting_scan(
        username: str, sites: dict[str, str] | None, config: ScanConfig
    ) -> dict[str, Any]:
        calls.append(username)
        return {"username": username, "summary": {"found": 1}, "results": []}

    store = JobStore(scan_fn=counting_scan, cache=MemoryResultStore())
    first = await store.create("alice", None, ScanConfig())
    await store.wait(first.id)
    second = await store.create("alice", None, ScanConfig())
    await store.wait(second.id)

    assert len(calls) == 1
    first_job = store.get(first.id)
    second_job = store.get(second.id)
    assert first_job is not None and first_job.cached is False
    assert second_job is not None and second_job.cached is True
    assert second_job.report == first_job.report


async def test_history_is_bounded() -> None:
    store = JobStore(scan_fn=_ok_scan, max_jobs=2)
    ids = []
    for name in ("aa", "bb", "cc"):
        job = await store.create(name, None, ScanConfig())
        ids.append(job.id)
        await store.wait(job.id)
    assert store.get(ids[0]) is None
    assert store.get(ids[2]) is not None
