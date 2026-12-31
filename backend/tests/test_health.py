"""Probes, security headers, metrics and the shape of errors. No database needed."""

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1 import health
from app.core.logging import redact_keys
from app.core.middleware import RequestContextMiddleware, SecurityHeadersMiddleware
from app.main import app

client = TestClient(app)


def test_health() -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "your_address": "testclient"}


@pytest.mark.parametrize(("redis_state", "expected"), [("ok", 200), ("off", 200), ("down", 503)])
def test_readyz_follows_its_checks(monkeypatch, redis_state, expected) -> None:
    monkeypatch.setattr(health, "_check_db", lambda: "ok")
    monkeypatch.setattr(health, "_check_redis", lambda: redis_state)
    resp = client.get("/api/v1/readyz")
    assert resp.status_code == expected
    assert resp.json()["checks"] == {"db": "ok", "redis": redis_state}


def _app(production: bool) -> TestClient:
    small = FastAPI()
    small.add_middleware(RequestContextMiddleware)
    small.add_middleware(SecurityHeadersMiddleware, production=production)

    @small.get("/boom")
    def boom():
        raise RuntimeError("secret detail: api_key=abc123")

    return TestClient(small)


def test_headers() -> None:
    dev, prod = _app(False).get("/x").headers, _app(True).get("/x").headers
    for headers in (dev, prod):
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["X-Frame-Options"] == "DENY"
        assert headers["Cache-Control"] == "no-store"
    assert "default-src 'none'" in prod["Content-Security-Policy"]
    assert "Strict-Transport-Security" in prod
    # /docs loads from a CDN and local HTTP has no TLS.
    assert "Content-Security-Policy" not in dev
    assert "Strict-Transport-Security" not in dev


def test_unexpected_errors_hide_their_cause() -> None:
    resp = _app(True).get("/boom")
    assert resp.status_code == 500
    assert resp.json()["error"]["code"] == "internal_error"
    assert "secret" not in resp.text
    assert resp.headers["X-Frame-Options"] == "DENY"


def test_docs_enabled_in_development() -> None:
    assert client.get("/openapi.json").status_code == 200


def test_unknown_paths_share_one_metric_label() -> None:
    assert client.get("/wp-admin/setup-1234.php").json()["error"]["message"] == "Not Found"
    text = client.get("/api/v1/metrics").text
    assert 'route="unmatched"' in text
    assert "wp-admin" not in text


@pytest.mark.parametrize(
    ("token", "production", "sent", "expected"),
    [
        ("", False, None, 200),
        ("", True, None, 404),
        ("s3cret", True, None, 401),
        ("s3cret", True, "wrong", 401),
        ("s3cret", True, "s3cret", 200),
    ],
)
def test_metrics_access(monkeypatch, token, production, sent, expected) -> None:
    settings = SimpleNamespace(metrics_token=token, is_production=production)
    monkeypatch.setattr(health, "get_settings", lambda: settings)
    headers = {"X-Metrics-Token": sent} if sent else {}
    assert client.get("/api/v1/metrics", headers=headers).status_code == expected


def test_api_keys_are_cut_from_logs() -> None:
    event = {"exception": "404 for url 'https://x/3/tv?api_key=abc123&page=1'", "status": 404}
    assert redact_keys(None, "error", event) == {
        "exception": "404 for url 'https://x/3/tv?api_key=***&page=1'",
        "status": 404,
    }
