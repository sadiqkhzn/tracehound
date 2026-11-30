from __future__ import annotations

from tracehound import api
from tracehound.engine.config import ScanConfig


def test_load_sites_returns_bootstrap() -> None:
    sites = api.load_sites()
    assert "github" in sites


async def test_scan_against_local_server(base_url: str) -> None:
    sites = {"local": f"{base_url}/found/{{}}"}
    config = ScanConfig(allow_private=True, retries=0)
    report = await api.scan("alice", sites=sites, config=config)
    assert report["summary"]["found"] == 1
    assert report["results"][0]["site"] == "local"
    assert report["results"][0]["verdict"] == "found"


async def test_scan_reports_not_found(base_url: str) -> None:
    sites = {"local": f"{base_url}/notfound/{{}}"}
    config = ScanConfig(allow_private=True, retries=0)
    report = await api.scan("ghost", sites=sites, config=config)
    assert report["summary"]["not_found"] == 1
