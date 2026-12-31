"""Shared API dependencies: the current user, request limits and the queue."""

from collections.abc import AsyncGenerator

import jwt
from anyio import CapacityLimiter
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import UnauthorizedError
from app.core.rate_limit import client_ip, hit
from app.core.security import decode_token
from app.infra.db import get_db
from app.infra.models import User

_bearer = HTTPBearer(auto_error=False)
# As many as there are worker threads for endpoints, which is anyio's default.
_places = CapacityLimiter(40)


async def wait_for_a_place() -> AsyncGenerator[None, None]:
    """Lets in as many requests at once as there are threads, the others wait here. A request
    keeps its database connection between its steps, and each step needs a thread. With more
    requests than threads, all threads could wait for a connection while the requests that
    have one wait for a thread. Runs after the body has arrived, so a slow sender takes no place."""
    async with _places:
        yield


def user_from_token(db: Session, token: str, token_type: str) -> User:
    try:
        payload = decode_token(token)
    except jwt.PyJWTError:
        raise UnauthorizedError("Invalid or expired token.") from None
    if payload.get("type") != token_type:
        raise UnauthorizedError("Invalid token type.")
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise UnauthorizedError("User no longer exists.")
    return user


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise UnauthorizedError("Authentication required.")
    return user_from_token(db, creds.credentials, "access")


def limit_by_ip(scope: str, limit: int, window_seconds: int = 60):
    def dependency(request: Request) -> None:
        hit(f"rl:{scope}:ip:{client_ip(request)}", limit, window_seconds)

    return dependency


def limit_by_user(scope: str, limit: int):
    def dependency(user: User = Depends(get_current_user)) -> User:
        hit(f"rl:{scope}:user:{user.id}", limit, 60)
        return user

    return dependency
