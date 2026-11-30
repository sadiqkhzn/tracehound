"""Score a page's features into a verdict with a confidence and reasons.

This is an explainable heuristic: a weighted sum of features passed through a
sigmoid, then cut into Found / Not Found / Maybe by two thresholds. It is a clean
seam for a trained model later - the model would replace :meth:`score` while the
threshold-and-explain logic stays. Every weight that fires also records a line of
evidence, so a verdict is never a black box.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .features import PageFeatures
from .models import Verdict

FOUND_THRESHOLD = 0.62
NOT_FOUND_THRESHOLD = 0.35
SIGMOID_SCALE = 6.0

#: Status codes that mean "cannot tell", so a page scored Not Found on them is
#: downgraded to Maybe: a block or outage is not the site's "no such user" page.
UNAVAILABLE_STATUS: frozenset[int] = frozenset({401, 403, 429, 500, 502, 503, 504})


@dataclass(slots=True)
class Detection:
    verdict: Verdict
    confidence: int
    score: float
    probability: float
    evidence: list[str]


def _sigmoid(z: float) -> float:
    z = max(-50.0, min(50.0, z))
    return 1.0 / (1.0 + math.exp(-z))


class HeuristicDetector:
    """Default, model-free detector. Deterministic and fully explainable."""

    def predict(self, page: PageFeatures) -> Detection:
        f = page.features
        evidence: list[str] = []
        score = 0.0

        if f["http_2xx"]:
            score += 4.0
        if f["http_404"]:
            score -= 10.0
            evidence.append("HTTP 404")
        if f["http_5xx"]:
            score -= 2.0
        if f["http_4xx"] and not f["http_404"]:
            score -= 3.0

        error_hits = f["error_keyword_count"]
        if error_hits:
            score -= 2.0 * error_hits
            evidence.append(f"error phrases in body ({int(error_hits)})")
        if f["title_error"]:
            score -= 5.0
            evidence.append("error phrase in page title")

        positive_hits = f["positive_keyword_count"]
        if positive_hits:
            score += 1.5 * positive_hits
            evidence.append(f"profile phrases in body ({int(positive_hits)})")

        if f["username_in_final_url"]:
            score += 3.0
            evidence.append("username retained in final URL")
        elif f["redirected"]:
            score -= 4.0
            evidence.append("redirected off the username URL")

        if f["og_type_profile"]:
            score += 6.0
            evidence.append("og:type=profile")
        if f["has_login_form"]:
            score -= 2.0
        if f["img_count"] > 5:
            score += 1.0

        probability = _sigmoid(score / SIGMOID_SCALE)
        verdict, confidence = self._classify(probability)

        if f["bot_wall"] and verdict is Verdict.FOUND:
            verdict, confidence = Verdict.MAYBE, min(confidence, 55)
            evidence.append("anti-bot/verification page")
        if verdict is Verdict.NOT_FOUND and int(f["status_code"]) in UNAVAILABLE_STATUS:
            verdict, confidence = Verdict.MAYBE, min(confidence, 55)
            evidence.append("response unavailable, not a true not-found")

        if not evidence:
            evidence.append(f"HTTP {int(f['status_code'])}, no strong signals")
        return Detection(verdict, confidence, round(score, 2), round(probability, 4), evidence)

    @staticmethod
    def _classify(probability: float) -> tuple[Verdict, int]:
        if probability > FOUND_THRESHOLD:
            distance = (probability - FOUND_THRESHOLD) / (1.0 - FOUND_THRESHOLD)
            return Verdict.FOUND, int(60 + 39 * _clamp(distance))
        if probability < NOT_FOUND_THRESHOLD:
            distance = (NOT_FOUND_THRESHOLD - probability) / NOT_FOUND_THRESHOLD
            return Verdict.NOT_FOUND, int(60 + 39 * _clamp(distance))
        center = (FOUND_THRESHOLD + NOT_FOUND_THRESHOLD) / 2.0
        half = (FOUND_THRESHOLD - NOT_FOUND_THRESHOLD) / 2.0
        distance = 1.0 - abs(probability - center) / half
        return Verdict.MAYBE, int(50 + 20 * _clamp(distance))


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))
