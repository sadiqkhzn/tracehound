"""Value types shared across the engine.

These are deliberately plain: a ``Verdict`` enum, a ``SiteCheck`` for one site's
outcome, and a ``ScanReport`` for the whole run. Everything the engine produces
is expressible as these, so exporters and interfaces never reach into engine
internals.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Verdict(str, Enum):
    """What the engine concluded about a username on a single site."""

    FOUND = "found"
    NOT_FOUND = "not_found"
    MAYBE = "maybe"
    ERROR = "error"

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value


@dataclass(slots=True)
class SiteCheck:
    """One site's result for one username.

    ``confidence`` is a 0-100 integer: how sure the engine is of ``verdict``,
    not the probability that the account exists. ``evidence`` carries the
    human-readable reasons behind the call so a report can explain itself.
    """

    site: str
    url: str
    final_url: str
    verdict: Verdict
    confidence: int
    status_code: int
    elapsed: float
    evidence: list[str] = field(default_factory=list)
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "site": self.site,
            "url": self.url,
            "final_url": self.final_url,
            "verdict": self.verdict.value,
            "confidence": self.confidence,
            "status_code": self.status_code,
            "elapsed": round(self.elapsed, 3),
            "evidence": list(self.evidence),
            "error": self.error,
        }


@dataclass(slots=True)
class ScanReport:
    """The full result of scanning one username across a set of sites."""

    username: str
    checks: list[SiteCheck] = field(default_factory=list)
    elapsed: float = 0.0

    @property
    def found(self) -> list[SiteCheck]:
        return [c for c in self.checks if c.verdict is Verdict.FOUND]

    def summary(self) -> dict[str, int]:
        counts = {v.value: 0 for v in Verdict}
        for check in self.checks:
            counts[check.verdict.value] += 1
        return counts

    def as_dict(self) -> dict[str, Any]:
        return {
            "username": self.username,
            "elapsed": round(self.elapsed, 3),
            "summary": self.summary(),
            "results": [c.as_dict() for c in self.checks],
        }
