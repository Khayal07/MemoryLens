from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException

from app.api.deps import wait_for_a_place
from app.api.v1 import (
    admin,
    analytics,
    auth,
    challenge,
    collections,
    constellation,
    feedback,
    health,
    items,
    search,
)
from app.core.config import get_settings
from app.core.errors import (
    AppError,
    app_error_handler,
    database_error_handler,
    http_exception_handler,
    request_validation_handler,
)
from app.core.logging import configure_logging
from app.core.middleware import (
    BodyLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)

settings = get_settings()
configure_logging()

# Hide the interactive schema/docs in production (they enumerate every endpoint).
app = FastAPI(
    title="Misremember API",
    version="0.1.0",
    description="Misremember it. We'll still find it.",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
    dependencies=[Depends(wait_for_a_place)],
)

app.add_middleware(BodyLimitMiddleware)
app.add_middleware(RequestContextMiddleware)
app.add_middleware(SecurityHeadersMiddleware, production=settings.is_production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    # Tokens travel in the Authorization header, so cookies stay disabled here.
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, request_validation_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(OperationalError, database_error_handler)
app.add_exception_handler(PoolTimeoutError, database_error_handler)

app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
for module in (
    health,
    search,
    items,
    collections,
    feedback,
    analytics,
    constellation,
    challenge,
    admin,
):
    app.include_router(module.router, prefix="/api/v1", tags=[module.__name__.split(".")[-1]])
