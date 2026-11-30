"""Request and response schemas for the HTTP service."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ScanRequest(BaseModel):
    username: str = Field(min_length=2, max_length=100)
    sites: dict[str, str] | None = None
    concurrency: int = Field(default=50, ge=1, le=500)
    timeout: float = Field(default=10.0, gt=0, le=120)


class JobCreated(BaseModel):
    id: str
    state: str


class JobView(BaseModel):
    id: str
    username: str
    state: str
    cached: bool = False
    report: dict[str, Any] | None = None
    error: str | None = None


class Health(BaseModel):
    status: str
    version: str
