"""While Redis is down, the database counts the requests."""

from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
import redis
from sqlalchemy import select, text

from app.core import rate_limit
from app.core.config import get_settings
from app.core.errors import RateLimitedError
from app.infra.models import RateLimit
from app.infra.redis import redis_unavailable


def test_still_limits_when_redis_is_down(db, monkeypatch):
    def broken():
        raise redis.ConnectionError("down")

    monkeypatch.setattr(rate_limit, "get_redis", broken)
    rate_limit.hit("k", limit=2, window_seconds=60)
    rate_limit.hit("k", limit=2, window_seconds=60)
    with pytest.raises(RateLimitedError):
        rate_limit.hit("k", limit=2, window_seconds=60)
    rate_limit.hit("other", limit=2, window_seconds=60)


def test_a_window_ends_and_old_counters_go(db, no_redis):
    for key in ("k", "old"):
        rate_limit.hit(key, limit=1, window_seconds=60)
    db.execute(text("update rate_limits set expires_at = now()"))
    db.commit()
    rate_limit.hit("k", limit=1, window_seconds=60)
    assert db.scalars(select(RateLimit.key)).all() == ["k"]


def test_accounts_share_a_daily_total(db, monkeypatch, no_redis):
    settings = SimpleNamespace(search_daily_quota=2, search_daily_total=3)
    monkeypatch.setattr(rate_limit, "get_settings", lambda: settings)
    rate_limit.charge_search(1)
    rate_limit.charge_search(1)
    with pytest.raises(RateLimitedError, match="Daily search limit"):
        rate_limit.charge_search(1)
    rate_limit.charge_search(2)
    with pytest.raises(RateLimitedError, match="search limit for today"):
        rate_limit.charge_search(3)


def test_cleaning_up_waits_for_nobody(db, no_redis):
    """Otherwise two requests could wait for each other's counter."""
    rate_limit.hit("other", limit=1, window_seconds=60)
    db.execute(text("update rate_limits set expires_at = now()"))
    db.commit()
    db.execute(text("select 1 from rate_limits for update"))  # another request counts on it
    with ThreadPoolExecutor(1) as pool:
        mine = pool.submit(rate_limit.hit, "mine", limit=1, window_seconds=60)
        try:
            mine.result(timeout=5)
        finally:
            db.rollback()
    assert set(db.scalars(select(RateLimit.key))) == {"mine", "other"}


def test_the_app_works_without_a_redis(client, monkeypatch):
    monkeypatch.undo()
    monkeypatch.setattr(get_settings(), "redis_url", "")
    assert redis_unavailable()
    assert client.get("/api/v1/readyz").json()["checks"] == {"db": "ok", "redis": "off"}
    login = {"email": "nobody@example.com", "password": "long-enough-1"}
    assert client.post("/api/v1/auth/login", json=login).status_code == 401


def test_many_requests_at_once_wait_their_turn(client, sign_up):
    """There are 40 threads and 6 connections. Without a queue some of them fail."""
    me = sign_up("a@example.com")
    with ThreadPoolExecutor(100) as pool:
        replies = pool.map(lambda _: client.get("/api/v1/searches", headers=me), range(100))
        assert {reply.status_code for reply in replies} == {200}
