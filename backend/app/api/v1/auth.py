"""Auth routes: register, login, refresh, me."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, limit_by_ip, user_from_token
from app.core.security import create_access_token, create_refresh_token
from app.infra.db import get_db
from app.infra.models import User
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services import auth_service

router = APIRouter()
# Only for the password endpoints. /me and /refresh run on every page load.
password_limit = Depends(limit_by_ip("auth", limit=20))


def _tokens(user_id: int) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user_id),
        refresh_token=create_refresh_token(user_id),
    )


@router.post(
    "/register", response_model=TokenResponse, status_code=201, dependencies=[password_limit]
)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = auth_service.register(db, body.email, body.password)
    return _tokens(user.id)


@router.post("/login", response_model=TokenResponse, dependencies=[password_limit])
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = auth_service.authenticate(db, body.email, body.password)
    return _tokens(user.id)


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return _tokens(user_from_token(db, body.refresh_token, "refresh").id)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut(id=user.id, email=user.email)
