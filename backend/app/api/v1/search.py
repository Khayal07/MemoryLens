"""Search + history routes. Search requires auth so every request maps to a user we
can rate-limit and bill; history/sharing require auth too."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.ai.cleaning import QueryError
from app.api.deps import get_current_user, limit_by_user
from app.core.config import get_settings
from app.core.errors import ValidationError
from app.infra.db import get_db
from app.infra.models import User
from app.schemas.common import RowId
from app.schemas.search import (
    SearchRequest,
    SearchResponse,
    SearchSummary,
    ShareResponse,
)
from app.services import search_service, share_service

router = APIRouter()


@router.post("/search", response_model=SearchResponse)
def search(
    body: SearchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(limit_by_user("search", get_settings().search_rate_per_min)),
) -> SearchResponse:
    try:
        return search_service.run_search(
            db, body.category, body.query, user.id, body.language
        )
    except QueryError as exc:
        raise ValidationError(str(exc)) from exc


@router.get("/searches", response_model=list[SearchSummary])
def history(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[SearchSummary]:
    return search_service.list_history(db, user.id)


@router.get("/searches/{search_id}", response_model=SearchResponse)
def past_search(
    search_id: RowId,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SearchResponse:
    return share_service.get_own(db, search_id, user.id)


@router.post("/searches/{search_id}/share", response_model=ShareResponse)
def share_search(
    search_id: RowId,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ShareResponse:
    return ShareResponse(token=share_service.create_share(db, search_id, user.id))


@router.get("/share/{token}", response_model=SearchResponse)
def shared_search(
    token: Annotated[str, Path(pattern=r"^[\w-]{22}$")], db: Session = Depends(get_db)
) -> SearchResponse:
    return share_service.get_shared(db, token)
