"""Redis client (cache + rate limiting). Single pooled client per process.

A DOWN or misconfigured Redis must never slow the app down. Two guards:
- short socket timeouts and only one more try, so that an unreachable host fails fast;
- a process-level circuit breaker so that once an operation fails, callers skip
  Redis entirely for a cooldown instead of each paying a fresh timeout (a DNS
  failure in particular is ~4s and isn't covered by socket_connect_timeout, and a
  single search does several Redis ops — those stack into ~minute-long requests)."""

import time
from functools import lru_cache

import certifi
import redis
from redis.backoff import ConstantBackoff
from redis.retry import Retry

from app.core.config import get_settings

_COOLDOWN_SECONDS = 30.0
_down_until = 0.0


@lru_cache
def get_redis() -> redis.Redis:
    url = get_settings().redis_url
    # Not every system has the certificates where Python looks for them.
    tls = {"ssl_ca_certs": certifi.where()} if url.startswith("rediss://") else {}
    return redis.Redis.from_url(
        url,
        decode_responses=True,
        socket_connect_timeout=1,
        socket_timeout=1,
        # The second try also replaces a connection the server has closed meanwhile.
        retry=Retry(ConstantBackoff(0.1), 1),
        **tls,
    )


def redis_unavailable() -> bool:
    """True without a Redis, and while it is in a failure cooldown — callers should skip it
    rather than pay another slow connect/DNS timeout on every operation."""
    return not get_settings().redis_url or time.monotonic() < _down_until


def note_redis_failure() -> None:
    """Open the circuit for a cooldown after a Redis operation fails."""
    global _down_until
    _down_until = time.monotonic() + _COOLDOWN_SECONDS
