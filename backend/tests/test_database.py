"""A database that sleeps or is gone."""

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.dialects.postgresql.psycopg import PGDialect_psycopg

from app.infra import db
from app.main import app


@pytest.fixture
def no_database(monkeypatch):
    """Every connection fails. Returns the list of tries."""
    db.engine.dispose()  # connections left open by other tests
    tries = []

    def connect(_self, *_args, **_kwargs):
        tries.append(1)
        raise psycopg.OperationalError('connection to server at "secret-host" failed')

    monkeypatch.setattr(PGDialect_psycopg, "connect", connect)
    monkeypatch.setattr(db.time, "sleep", lambda _: None)
    return tries


def test_connecting_is_tried_twice_then_the_user_is_told(no_database, no_redis):
    resp = TestClient(app).post("/api/v1/auth/refresh", json={"refresh_token": _token()})
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "unavailable"
    assert "secret-host" not in resp.text
    assert len(no_database) == 2


def test_a_database_that_wakes_up_is_not_noticed(monkeypatch, no_redis):
    answers = [psycopg.OperationalError("starting up"), "connection"]

    def connect(_self, *_args, **_kwargs):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(PGDialect_psycopg, "connect", connect)
    monkeypatch.setattr(db.time, "sleep", lambda _: None)
    dialect = PGDialect_psycopg()
    assert (db._first_try(dialect, None, [], {}) or dialect.connect()) == "connection"


@pytest.mark.parametrize("scheme", ["postgresql", "postgresql+psycopg"])
def test_addresses_as_the_hosting_shows_them(scheme):
    engine = db.make_engine(f"{scheme}://u:p@host/db?sslmode=require")
    assert engine.url.render_as_string(hide_password=False) == (
        "postgresql+psycopg://u:p@host/db?sslmode=require"
    )


def _token() -> str:
    from app.core.security import create_refresh_token

    return create_refresh_token(1)
