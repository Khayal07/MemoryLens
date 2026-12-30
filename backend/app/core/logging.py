"""Structured logging: JSON lines in production, readable lines in development."""

import logging
import re
import sys

import structlog

from app.core.config import get_settings

_KEY_IN_URL = re.compile(r"((?:api_?key|key|token)=)[^&\s'\"]+", re.I)


def redact_keys(_logger, _method: str, event: dict) -> dict:
    """Exception texts can contain a request URL, and some catalog APIs take the key there."""
    return {
        name: _KEY_IN_URL.sub(r"\1***", value) if isinstance(value, str) else value
        for name, value in event.items()
    }


def configure_logging() -> None:
    is_dev = not get_settings().is_production

    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=logging.INFO)
    # httpx logs every request URL at INFO, keys included.
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.format_exc_info,
            redact_keys,
            structlog.dev.ConsoleRenderer() if is_dev else structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        cache_logger_on_first_use=True,
    )
