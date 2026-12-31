"""Typed application errors + a consistent JSON error envelope:
    {"error": {"code": "...", "message": "..."}}
Services raise these; the API translates them to HTTP responses in main.py."""

import structlog
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

log = structlog.get_logger()


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"


class DailyLimitError(RateLimitedError):
    code = "daily_limit"


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.message)


async def request_validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    """Names the field and the problem. FastAPI's default also echoes the submitted
    value, which can be a password."""
    first = exc.errors()[0]
    field = first["loc"][-1] if first["loc"] else "request"
    return error_response(422, "validation_error", f"{field}: {first['msg']}")


async def database_error_handler(_: Request, exc: Exception) -> JSONResponse:
    """The database is asleep, full or gone. The text of the error can name its address."""
    log.warning("database.unavailable", error=type(getattr(exc, "orig", None) or exc).__name__)
    return error_response(503, "unavailable", "The database doesn't answer. Try again in a moment.")


async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    return error_response(exc.status_code, "http_error", str(exc.detail))
