"""Request limits: Redis counting, the in-process fallback, and whose address counts."""

from types import SimpleNamespace

import pytest
import redis
from starlette.requests import Request

from app.api import deps
from app.core import rate_limit
from app.core.errors import RateLimitedError


class FakeRedis:
    """Just enough of SET NX EX + INCR in a pipeline."""

    def __init__(self, down: bool = False) -> None:
        self.counts: dict[str, int] = {}
        self.ttls: dict[str, int] = {}
        self.down = down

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
        if self.down:
            raise redis.ConnectionError("down")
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


def test_still_limits_when_redis_is_down(monkeypatch):
    monkeypatch.setattr(rate_limit, "get_redis", lambda: FakeRedis(down=True))
    rate_limit.hit("k", limit=2, window_seconds=60)
    rate_limit.hit("k", limit=2, window_seconds=60)
    with pytest.raises(RateLimitedError):
        rate_limit.hit("k", limit=2, window_seconds=60)


def test_local_window_expires(monkeypatch, no_redis):
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: clock.now)
    rate_limit.hit("k", limit=1, window_seconds=60)
    clock.now += 61
    rate_limit.hit("k", limit=1, window_seconds=60)


def test_forwarded_headers_from_the_caller_are_ignored():
    spoofed = _request({"x-forwarded-for": "9.9.9.9", "x-real-ip": "9.9.9.9"})
    assert rate_limit.client_ip(spoofed) == "1.2.3.4"


def test_configured_proxy_header_is_used(monkeypatch):
    settings = SimpleNamespace(client_ip_header="x-real-ip")
    monkeypatch.setattr(rate_limit, "get_settings", lambda: settings)
    request = _request({"x-real-ip": "5.6.7.8", "x-forwarded-for": "9.9.9.9"})
    assert rate_limit.client_ip(request) == "5.6.7.8"
    assert rate_limit.client_ip(_request()) == "1.2.3.4"


class TestSearchBudget:
    @pytest.fixture(autouse=True)
    def _settings(self, monkeypatch, no_redis):
        settings = SimpleNamespace(
            search_rate_per_min=2, search_daily_quota=100, search_daily_total=3
        )
        monkeypatch.setattr(deps, "get_settings", lambda: settings)

    def test_one_user_cannot_burst(self):
        user = SimpleNamespace(id=1)
        deps.search_budget(user)
        deps.search_budget(user)
        with pytest.raises(RateLimitedError, match="slow down"):
            deps.search_budget(user)

    def test_many_accounts_share_the_daily_total(self):
        for user_id in (1, 2, 3):
            deps.search_budget(SimpleNamespace(id=user_id))
        with pytest.raises(RateLimitedError, match="search limit for today"):
            deps.search_budget(SimpleNamespace(id=4))
