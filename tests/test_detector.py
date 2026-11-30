from __future__ import annotations

from tracehound.engine.detector import HeuristicDetector
from tracehound.engine.features import PageFeatures
from tracehound.engine.models import Verdict

_KEYS = (
    "status_code",
    "http_2xx",
    "http_404",
    "http_3xx",
    "http_4xx",
    "http_5xx",
    "redirected",
    "username_in_final_url",
    "error_keyword_count",
    "positive_keyword_count",
    "title_error",
    "bot_wall",
    "has_login_form",
    "og_type_profile",
    "img_count",
    "body_length",
)


def _page(**overrides: float) -> PageFeatures:
    features = dict.fromkeys(_KEYS, 0.0)
    features.update(overrides)
    return PageFeatures(features=features)


def test_strong_profile_is_found() -> None:
    page = _page(
        status_code=200,
        http_2xx=1.0,
        positive_keyword_count=5.0,
        username_in_final_url=1.0,
        og_type_profile=1.0,
    )
    detection = HeuristicDetector().predict(page)
    assert detection.verdict is Verdict.FOUND
    assert detection.confidence >= 60
    assert detection.evidence


def test_error_page_is_not_found() -> None:
    page = _page(
        status_code=404, http_404=1.0, http_4xx=1.0, title_error=1.0, error_keyword_count=3.0
    )
    assert HeuristicDetector().predict(page).verdict is Verdict.NOT_FOUND


def test_neutral_page_is_maybe() -> None:
    assert HeuristicDetector().predict(_page(status_code=200)).verdict is Verdict.MAYBE


def test_bot_wall_downgrades_found_to_maybe() -> None:
    page = _page(
        status_code=200,
        http_2xx=1.0,
        positive_keyword_count=5.0,
        og_type_profile=1.0,
        bot_wall=1.0,
    )
    detection = HeuristicDetector().predict(page)
    assert detection.verdict is Verdict.MAYBE
    assert any("anti-bot" in reason for reason in detection.evidence)


def test_unavailable_status_downgrades_not_found() -> None:
    page = _page(status_code=403, http_4xx=1.0, title_error=1.0, error_keyword_count=5.0)
    detection = HeuristicDetector().predict(page)
    assert detection.verdict is Verdict.MAYBE
