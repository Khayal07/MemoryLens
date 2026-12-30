"""Request limits, counted in Redis. While Redis is down the counts move to process
memory: a Redis outage must not switch off login limits or the cap on paid searches."""

import time
from datetime import UTC, datetime, timedelta
from threading import Lock

import redis
import structlog
from fastapi import Request

from app.core.config import get_settings
from app.core.errors import DailyLimitError, RateLimitedError
from app.infra.redis import get_redis, note_redis_failure, redis_unavailable

log = structlog.get_logger()

_LOCAL_KEYS_MAX = 10_000
_local_counts: dict[str, tuple[int, float]] = {}
_local_lock = Lock()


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
    return _count_locally(key, window_seconds)


def _count_locally(key: str, window_seconds: int) -> int:
    now = time.monotonic()
    with _local_lock:
        if len(_local_counts) >= _LOCAL_KEYS_MAX:
            for old in [k for k, (_, expires) in _local_counts.items() if expires <= now]:
                del _local_counts[old]
        count, expires = _local_counts.get(key, (0, 0.0))
        if expires <= now:
            count, expires = 0, now + window_seconds
        _local_counts[key] = (count + 1, expires)
        return count + 1


def client_ip(request: Request) -> str:
    """The socket peer, or the header our own proxy sets (CLIENT_IP_HEADER). Any other
    forwarding header comes from the caller and could be used to dodge limits."""
    header = get_settings().client_ip_header
    if header and (value := request.headers.get(header)):
        return value.strip()
    return request.client.host if request.client else "unknown"
