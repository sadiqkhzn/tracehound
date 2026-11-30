"""Turn a fetched page into the numeric features the detector scores.

The extractor never decides anything; it only measures. Every value is a plain
float so the detector (and, later, a trained model) can consume the same vector.
``signals`` carries a few human-readable strings used only to explain a verdict.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import unquote, urlparse

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from .fetch import FetchResult
from .keywords import (
    BOT_WALL_KEYWORDS,
    ERROR_KEYWORDS,
    POSITIVE_KEYWORDS,
    TITLE_ERROR_KEYWORDS,
)


@dataclass(slots=True)
class PageFeatures:
    """The measured page: numeric ``features`` plus readable ``signals``."""

    features: dict[str, float]
    signals: dict[str, str] = field(default_factory=dict)


def _count_hits(text: str, needles: frozenset[str]) -> int:
    return sum(1 for needle in needles if needle in text)


def _username_in_url(url: str, username: str) -> bool:
    try:
        path = unquote(urlparse(url).path).lower()
    except ValueError:
        return False
    return username.lower() in path


class FeatureExtractor:
    """Extract detection features from a :class:`FetchResult`."""

    def extract(self, result: FetchResult, username: str) -> PageFeatures:
        tree = HTMLParser(result.body or "")
        title_node = tree.css_first("title")
        title = (title_node.text() if title_node is not None else "") or ""
        body_node = tree.body
        text = (body_node.text(separator=" ") if body_node is not None else tree.text()) or ""
        lowered = text.lower()
        lowered_title = title.lower()

        status = result.status
        features: dict[str, float] = {
            "status_code": float(status),
            "http_2xx": 1.0 if 200 <= status < 300 else 0.0,
            "http_404": 1.0 if status == 404 else 0.0,
            "http_3xx": 1.0 if 300 <= status < 400 else 0.0,
            "http_4xx": 1.0 if 400 <= status < 500 else 0.0,
            "http_5xx": 1.0 if 500 <= status < 600 else 0.0,
            "redirected": 1.0 if result.redirects > 0 else 0.0,
            "username_in_final_url": 1.0 if _username_in_url(result.final_url, username) else 0.0,
            "error_keyword_count": float(_count_hits(lowered, ERROR_KEYWORDS)),
            "positive_keyword_count": float(_count_hits(lowered, POSITIVE_KEYWORDS)),
            "title_error": 1.0 if _count_hits(lowered_title, TITLE_ERROR_KEYWORDS) else 0.0,
            "bot_wall": 1.0
            if _count_hits(f"{lowered_title} {lowered}", BOT_WALL_KEYWORDS)
            else 0.0,
            "has_login_form": float(self._has_login_form(tree)),
            "og_type_profile": float(self._og_type_profile(tree)),
            "img_count": float(len(tree.css("img"))),
            "body_length": float(len(result.body or "")),
        }
        signals = {"title": title.strip()[:200]}
        return PageFeatures(features=features, signals=signals)

    @staticmethod
    def _has_login_form(tree: HTMLParser) -> bool:
        return any(node.css_first("input[type=password]") is not None for node in tree.css("form"))

    @staticmethod
    def _og_type_profile(tree: HTMLParser) -> bool:
        node = tree.css_first('meta[property="og:type"]')
        if node is None:
            return False
        return (node.attributes.get("content") or "").lower() == "profile"
