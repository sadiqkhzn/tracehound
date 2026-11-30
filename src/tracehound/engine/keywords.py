"""Keyword sets used by feature extraction.

Matching is substring-on-lowercased-text, so every entry is lowercase. These are
intentionally broad, English-first signals; the detector weighs them rather than
trusting any single hit, so a stray word never decides a verdict on its own.
"""

from __future__ import annotations

#: Phrases a page shows when a profile does not exist.
ERROR_KEYWORDS: frozenset[str] = frozenset(
    {
        "not found",
        "page not found",
        "doesn't exist",
        "does not exist",
        "no such user",
        "user not found",
        "profile not found",
        "account not found",
        "account suspended",
        "account disabled",
        "account terminated",
        "isn't available",
        "is not available",
        "sorry, this page",
        "couldn't find",
        "cannot find",
        "no results found",
        "404",
    }
)

#: Phrases that suggest a real, populated profile page.
POSITIVE_KEYWORDS: frozenset[str] = frozenset(
    {
        "followers",
        "following",
        "subscribe",
        "subscribers",
        "posts",
        "joined",
        "member since",
        "profile",
        "timeline",
        "repositories",
        "bio",
        "verified",
        "activity",
        "uploads",
        "reviews",
        "friends",
        "connections",
    }
)

#: Error phrases that carry extra weight when found in the page title.
TITLE_ERROR_KEYWORDS: frozenset[str] = frozenset(
    {
        "not found",
        "404",
        "page not found",
        "error",
        "oops",
        "doesn't exist",
        "does not exist",
    }
)

#: Markers of an anti-bot, verification or outage interstitial - a page that is
#: neither a profile nor a reliable "no such user" answer.
BOT_WALL_KEYWORDS: frozenset[str] = frozenset(
    {
        "just a moment",
        "checking your browser",
        "verify you are human",
        "are you human",
        "captcha",
        "access denied",
        "attention required",
        "too many requests",
        "security verification",
        "temporarily unavailable",
    }
)
