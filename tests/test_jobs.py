from __future__ import annotations

from typing import Any

from tracehound.engine.config import ScanConfig
from tracehound.service.jobs import JobState, JobStore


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


async def test_history_is_bounded() -> None:
    store = JobStore(scan_fn=_ok_scan, max_jobs=2)
    ids = []
    for name in ("aa", "bb", "cc"):
        job = await store.create(name, None, ScanConfig())
        ids.append(job.id)
        await store.wait(job.id)
    assert store.get(ids[0]) is None
    assert store.get(ids[2]) is not None
