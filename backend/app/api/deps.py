"""Shared API dependencies: the current user and request limits."""

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import UnauthorizedError
from app.core.rate_limit import client_ip, hit
from app.core.security import decode_token
from app.infra.db import get_db
from app.infra.models import User

_bearer = HTTPBearer(auto_error=False)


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


def limit_by_user(scope: str, limit: int, window_seconds: int = 60):
    def dependency(user: User = Depends(get_current_user)) -> User:
        hit(f"rl:{scope}:user:{user.id}", limit, window_seconds)
        return user

    return dependency
