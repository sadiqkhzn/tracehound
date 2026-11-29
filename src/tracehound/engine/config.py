"""Runtime configuration for a scan.

One frozen-ish dataclass carried through the whole pipeline. Defaults are chosen
to be safe on a laptop: a bounded connection pool, short idle keep-alive so a
wide scan does not exhaust file descriptors, and a per-request timeout well under
the per-site deadline the scanner enforces on top.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

#: Advertised to every site. A real desktop UA avoids the trivially-blocked
#: default while staying honest about being a client, not a specific person.
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

#: aiohttp caps a single header line at ~8 KiB and raises when a site exceeds it
#: instead of returning the page. Some real sites ship very large headers, so the
#: limit is raised rather than left to fail the fetch.
MAX_HEADER_BYTES = 65_536


def default_user_agent() -> str:
    return DEFAULT_USER_AGENT


@dataclass(slots=True)
class ScanConfig:
    """Everything the scanner and the HTTP layer need to know."""

    concurrency: int = 50
    timeout: float = 10.0
    retries: int = 2
    backoff_base: float = 0.5
    backoff_cap: float = 8.0
    jitter: float = 0.25
    per_domain_delay: float = 0.2
    max_body_bytes: int = 100_000
    user_agent: str = DEFAULT_USER_AGENT
    allow_private: bool = False
    proxy: str | None = None
    output_dir: Path = Path("results")

    def headers(self) -> dict[str, str]:
        return {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.7",
            "Connection": "keep-alive",
        }
