"""Shared test setup. The environment is set before any app module reads it."""

import os

os.environ["ENV"] = "development"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://nobody@127.0.0.1:1/none?connect_timeout=1"
)

import pytest

from app.core import rate_limit
from app.infra import redis as redis_mod


@pytest.fixture(autouse=True)
def _reset_limits():
    """The Redis circuit breaker and the in-process counters are global."""
    redis_mod._down_until = 0.0
    rate_limit._local_counts.clear()


@pytest.fixture
def no_redis(monkeypatch):
    for module in ("app.core.rate_limit", "app.infra.cache"):
        monkeypatch.setattr(f"{module}.redis_unavailable", lambda: True)
