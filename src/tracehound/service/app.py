"""The FastAPI application: start a scan, poll it, check health.

``create_app`` builds a fresh app around a :class:`JobStore`, which makes it easy
to inject a store (or a fake scan) in tests. A module-level ``app`` is provided for
``uvicorn tracehound.service.app:app``.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from .. import __version__
from ..engine.config import ScanConfig
from ..store import MemoryResultStore
from .jobs import JobStore
from .models import Health, JobCreated, JobView, ScanRequest

#: How long the default in-memory cache keeps a scan result (seconds).
DEFAULT_CACHE_TTL = 300.0


def create_app(store: JobStore | None = None) -> FastAPI:
    app = FastAPI(title="tracehound", version=__version__)
    jobs = store or JobStore(cache=MemoryResultStore(), cache_ttl=DEFAULT_CACHE_TTL)

    @app.get("/healthz", response_model=Health)
    async def healthz() -> Health:
        return Health(status="ok", version=__version__)

    @app.post("/scans", response_model=JobCreated, status_code=202)
    async def create_scan(request: ScanRequest) -> JobCreated:
        config = ScanConfig(concurrency=request.concurrency, timeout=request.timeout)
        job = await jobs.create(request.username, request.sites, config)
        return JobCreated(id=job.id, state=job.state.value)

    @app.get("/scans/{job_id}", response_model=JobView)
    async def get_scan(job_id: str) -> JobView:
        job = jobs.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="job not found")
        return JobView(
            id=job.id,
            username=job.username,
            state=job.state.value,
            cached=job.cached,
            report=job.report,
            error=job.error,
        )

    return app


app = create_app()


def run(host: str = "127.0.0.1", port: int = 8000) -> None:  # pragma: no cover - entry point
    """Serve the app with uvicorn (``tracehound-serve``)."""
    import uvicorn

    uvicorn.run(app, host=host, port=port)
