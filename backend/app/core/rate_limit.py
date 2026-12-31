"""Request limits, counted in Redis. While Redis is down they are counted in the database: an
outage must not switch off login limits or the cap on paid searches. Memory would not do,
because on Vercel several copies of the app run side by side."""

from datetime import UTC, datetime, timedelta

import redis
import structlog
from fastapi import Request
from sqlalchemy import case, delete, func, select
from sqlalchemy.dialects.postgresql import insert

from app.core.config import get_settings
from app.core.errors import DailyLimitError, RateLimitedError
from app.core.security import token_matches
from app.infra.db import make_engine
from app.infra.models import RateLimit
from app.infra.redis import get_redis, note_redis_failure, redis_unavailable

log = structlog.get_logger()

# Its own connections: most requests hold one from the main pool while they are counted. With
# one pool for both, parallel requests could take all of them and wait for each other.
_counters = make_engine(
    get_settings().database_url, pool_size=1, max_overflow=1, pool_recycle=240, pool_pre_ping=True
)


def hit(
    key: str,
    limit: int,
    window_seconds: int,
    error: RateLimitedError | None = None,
) -> None:
    """Count one use of `key` and raise once it exceeds `limit` in a fixed window."""
    if _count(key, window_seconds) > limit:
        raise error or RateLimitedError("Too many requests. Please slow down.")


def charge_search(user_id: int) -> None:
    """Count one search that calls paid models, against the user's day and everybody's."""
    settings = get_settings()
    now = datetime.now(UTC)
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    rest_of_day = max(1, int((midnight - now).total_seconds()))
    hit(
        f"q:search:user:{user_id}:{now.date()}",
        settings.search_daily_quota,
        rest_of_day,
        DailyLimitError("Daily search limit reached. Please try again tomorrow."),
    )
    hit(
        f"q:search:all:{now.date()}",
        settings.search_daily_total,
        rest_of_day,
        DailyLimitError("Misremember has reached its search limit for today. Try again tomorrow."),
    )


def _count(key: str, window_seconds: int) -> int:
    if not redis_unavailable():
        try:
            with get_redis().pipeline() as pipe:
                # One transaction, so a crash can't leave a counter without an expiry.
                pipe.set(key, 0, ex=window_seconds, nx=True)
                pipe.incr(key)
                return pipe.execute()[1]
        except redis.RedisError as exc:
            note_redis_failure()
            log.warning("rate_limit.redis_unavailable", error=type(exc).__name__)
    return _count_in_database(key, window_seconds)


def _count_in_database(key: str, window_seconds: int) -> int:
    ends = func.now() + timedelta(seconds=window_seconds)
    over = RateLimit.expires_at <= func.now()
    count = (
        insert(RateLimit)
        .values(key=key, count=1, expires_at=ends)
        .on_conflict_do_update(
            index_elements=["key"],
            set_={
                "count": case((over, 1), else_=RateLimit.count + 1),
                "expires_at": case((over, ends), else_=RateLimit.expires_at),
            },
        )
        .returning(RateLimit.count)
    )
    # Rows that another request is counting on right now are left for the next time. Waiting
    # for them could end with two requests waiting for each other.
    ended = select(RateLimit.key).where(over).with_for_update(skip_locked=True)
    with _counters.begin() as connection:
        used = connection.execute(count).scalar_one()
        if used == 1:
            connection.execute(delete(RateLimit).where(RateLimit.key.in_(ended)))
    return used


def client_ip(request: Request) -> str:
    """The address the limits count for. A caller can send any header, so only two are
    believed: the one our website sends together with ORIGIN_SECRET, and the one that the
    server in front of the API overwrites (CLIENT_IP_HEADER)."""
    settings, headers = get_settings(), request.headers
    if visitor := headers.get("x-visitor-ip"):
        if settings.origin_secret and token_matches(
            headers.get("x-origin-secret"), settings.origin_secret
        ):
            return visitor.strip()
        # Either forged, or ORIGIN_SECRET is not the same in both projects. Then all visitors
        # of the website count as one.
        log.warning("client_ip.origin_secret_wrong")
    if settings.client_ip_header and (value := headers.get(settings.client_ip_header)):
        return value.strip()
    return request.client.host if request.client else "unknown"
