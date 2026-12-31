"""Request limits: counting in Redis, and whose address counts. The fallback to the database is
in integration/test_limits.py."""

from types import SimpleNamespace

import pytest
from starlette.requests import Request

from app.core import rate_limit
from app.core.errors import RateLimitedError


class FakeRedis:
    """Just enough of SET NX EX + INCR in a pipeline."""

    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.ttls: dict[str, int] = {}

    def pipeline(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def set(self, key, value, ex, nx):
        self.key = key
        if key not in self.counts:
            self.counts[key], self.ttls[key] = value, ex

    def incr(self, key):
        self.counts[key] += 1

    def execute(self):
        return [True, self.counts[self.key]]


@pytest.fixture
def fake_redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(rate_limit, "get_redis", lambda: fake)
    return fake


def _request(headers: dict | None = None) -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request({"type": "http", "headers": raw, "client": ("1.2.3.4", 1)})


def test_blocks_after_the_limit_and_sets_a_ttl(fake_redis):
    for _ in range(3):
        rate_limit.hit("k", limit=3, window_seconds=60)
    with pytest.raises(RateLimitedError):
        rate_limit.hit("k", limit=3, window_seconds=60)
    assert fake_redis.ttls == {"k": 60}


def test_keys_are_independent(fake_redis):
    rate_limit.hit("a", limit=1, window_seconds=60)
    rate_limit.hit("b", limit=1, window_seconds=60)
    with pytest.raises(RateLimitedError):
        rate_limit.hit("a", limit=1, window_seconds=60)


def test_forwarded_headers_from_the_caller_are_ignored():
    spoofed = _request({"x-forwarded-for": "9.9.9.9", "x-real-ip": "9.9.9.9"})
    assert rate_limit.client_ip(spoofed) == "1.2.3.4"


def _use(monkeypatch, client_ip_header: str = "", origin_secret: str = "") -> None:
    settings = SimpleNamespace(client_ip_header=client_ip_header, origin_secret=origin_secret)
    monkeypatch.setattr(rate_limit, "get_settings", lambda: settings)


def test_configured_proxy_header_is_used(monkeypatch):
    _use(monkeypatch, client_ip_header="x-real-ip")
    request = _request({"x-real-ip": "5.6.7.8", "x-forwarded-for": "9.9.9.9"})
    assert rate_limit.client_ip(request) == "5.6.7.8"
    assert rate_limit.client_ip(_request()) == "1.2.3.4"


@pytest.mark.parametrize(
    ("sent", "believed"),
    [
        ({"x-origin-secret": "s3cret", "x-visitor-ip": "7.7.7.7"}, "7.7.7.7"),
        ({"x-origin-secret": "guess", "x-visitor-ip": "7.7.7.7"}, "5.6.7.8"),
        ({"x-visitor-ip": "7.7.7.7"}, "5.6.7.8"),
        ({"x-origin-secret": "s3cret"}, "5.6.7.8"),
    ],
)
def test_visitor_address_needs_the_secret_of_the_website(monkeypatch, sent, believed):
    _use(monkeypatch, client_ip_header="x-real-ip", origin_secret="s3cret")
    assert rate_limit.client_ip(_request({"x-real-ip": "5.6.7.8", **sent})) == believed


def test_without_a_secret_nobody_can_name_the_visitor(monkeypatch):
    _use(monkeypatch, client_ip_header="x-real-ip")
    request = _request({"x-real-ip": "5.6.7.8", "x-origin-secret": "", "x-visitor-ip": "7.7.7.7"})
    assert rate_limit.client_ip(request) == "5.6.7.8"
