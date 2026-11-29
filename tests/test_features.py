from __future__ import annotations

from tracehound.engine.features import FeatureExtractor

from conftest import make_result, not_found_html, profile_html


def test_profile_page_features() -> None:
    result = make_result("http://host/alice", status=200, body=profile_html("alice"))
    features = FeatureExtractor().extract(result, "alice").features
    assert features["http_2xx"] == 1.0
    assert features["og_type_profile"] == 1.0
    assert features["positive_keyword_count"] >= 3
    assert features["username_in_final_url"] == 1.0
    assert features["title_error"] == 0.0


def test_not_found_page_features() -> None:
    result = make_result("http://host/bob", status=404, body=not_found_html())
    features = FeatureExtractor().extract(result, "bob").features
    assert features["http_404"] == 1.0
    assert features["title_error"] == 1.0
    assert features["error_keyword_count"] >= 1


def test_login_form_detected() -> None:
    result = make_result("http://host/x", status=200, body="<form><input type='password'></form>")
    features = FeatureExtractor().extract(result, "x").features
    assert features["has_login_form"] == 1.0


def test_bot_wall_detected() -> None:
    result = make_result("http://host/x", status=200, body="<title>Just a moment...</title>")
    features = FeatureExtractor().extract(result, "x").features
    assert features["bot_wall"] == 1.0


def test_signals_include_title() -> None:
    page = FeatureExtractor().extract(make_result("http://h/a", body=profile_html("neo")), "neo")
    assert page.signals["title"] == "neo"
