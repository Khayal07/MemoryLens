"""Request middleware: request id, timing, one log line and metrics per request, a body
size limit, a safe answer for unexpected errors, and security headers."""

import time
from uuid import uuid4

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core import metrics
from app.core.errors import error_response

log = structlog.get_logger()

# The largest valid body is a 1000-character memory.
MAX_BODY_BYTES = 64 * 1024
_METHODS = {"GET", "HEAD", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"}


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = uuid4().hex[:12]
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        start = time.perf_counter()
        response = await _respond(request, call_next)
        elapsed = time.perf_counter() - start

        # Labels must come from a fixed set: a scanner sends endless paths and methods.
        route = getattr(request.scope.get("route"), "path", "unmatched")
        method = request.method if request.method in _METHODS else "other"
        metrics.observe(method, route, response.status_code, elapsed)
        log.info(
            "request",
            method=method,
            route=route,
            status=response.status_code,
            duration_ms=round(elapsed * 1000, 1),
        )
        response.headers["X-Request-ID"] = request_id
        return response


async def _respond(request: Request, call_next) -> Response:
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > MAX_BODY_BYTES:
        return error_response(413, "too_large", "Request is too large.")
    try:
        return await call_next(request)
    except Exception:
        log.exception("request.failed")
        return error_response(500, "internal_error", "Something went wrong on our side.")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """The API only serves JSON, so its CSP allows nothing. Development skips CSP because
    /docs loads its page from a CDN, and HSTS because it needs HTTPS."""

    def __init__(self, app, production: bool) -> None:
        super().__init__(app)
        self.headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
        }
        if production:
            self.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
            self.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.update(self.headers)
        return response
