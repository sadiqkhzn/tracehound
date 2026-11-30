"""Optional HTTP service that exposes the scanner as an async job API.

Install with the ``serve`` extra. The engine is untouched: the service is a thin
layer that accepts a scan request, runs it as a background job, and lets the
caller poll for the result. Run it with ``uvicorn tracehound.service.app:app`` or
the ``tracehound-serve`` command.
"""

from .app import create_app
from .jobs import JobState, JobStore

__all__ = ["JobState", "JobStore", "create_app"]
