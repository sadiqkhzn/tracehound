from __future__ import annotations

import time
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tracehound.engine.config import ScanConfig
from tracehound.service.app import create_app
from tracehound.service.jobs import JobStore


async def _ok_scan(
    username: str, sites: dict[str, str] | None, config: ScanConfig
) -> dict[str, Any]:
    return {"username": username, "summary": {"found": 2}, "results": []}


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app(JobStore(scan_fn=_ok_scan))) as test_client:
        yield test_client


def test_healthz(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_scan_lifecycle(client: TestClient) -> None:
    created = client.post("/scans", json={"username": "alice"})
    assert created.status_code == 202
    job_id = created.json()["id"]

    body: dict[str, Any] = {}
    for _ in range(40):
        poll = client.get(f"/scans/{job_id}")
        assert poll.status_code == 200
        body = poll.json()
        if body["state"] == "done":
            break
        time.sleep(0.05)

    assert body["state"] == "done"
    assert body["report"]["summary"]["found"] == 2


def test_unknown_job_returns_404(client: TestClient) -> None:
    assert client.get("/scans/does-not-exist").status_code == 404


def test_short_username_is_rejected(client: TestClient) -> None:
    assert client.post("/scans", json={"username": "a"}).status_code == 422
