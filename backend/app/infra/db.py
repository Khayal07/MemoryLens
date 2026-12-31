"""Database engine and session factory."""

import time
from collections.abc import Generator

import psycopg
import structlog
from sqlalchemy import URL, Engine, create_engine, event, make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

log = structlog.get_logger()


def make_engine(address: str | URL, **options) -> Engine:
    engine = create_engine(
        # Hosted databases show their address without the driver.
        make_url(address).set(drivername="postgresql+psycopg"),
        # A connection pooler can hand every transaction to another server connection, and
        # statements prepared on one don't exist on the next.
        connect_args={"connect_timeout": 5, "prepare_threshold": None},
        **options,
    )
    event.listen(engine, "do_connect", _first_try)
    return engine


def _first_try(dialect, _record, args, kwargs):
    """Hosted databases sleep when nobody uses them, and the first connection can fail while
    they wake up. Returning nothing makes SQLAlchemy connect itself, which is the second try."""
    try:
        return dialect.connect(*args, **kwargs)
    except psycopg.OperationalError:
        log.warning("db.connecting_again")
        time.sleep(0.5)


# Small, because on Vercel every running copy of the app has its own pool. Searches give their
# connection back while the language model answers. A sleeping database drops its connections,
# so old ones are replaced and each one is checked before it is used.
engine = make_engine(
    get_settings().database_url,
    pool_size=2,
    max_overflow=4,
    pool_timeout=10,
    pool_recycle=240,
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
