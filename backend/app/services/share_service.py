"""Stored searches as they were answered: for their owner, and for anyone holding the
unguessable token of a shared one."""

import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.infra.models import Search
from app.schemas.search import SearchResponse


def get_own(db: Session, search_id: int, user_id: int) -> SearchResponse:
    return _stored(_own(db, search_id, user_id))


def get_shared(db: Session, token: str) -> SearchResponse:
    return _stored(db.scalar(select(Search).where(Search.share_token == token)))


def create_share(db: Session, search_id: int, user_id: int) -> str:
    """The token of the user's search, made on the first request."""
    search = _own(db, search_id, user_id)
    if not search.share_token:
        search.share_token = secrets.token_urlsafe(16)  # 22 url-safe chars
        db.commit()
    return search.share_token


def _own(db: Session, search_id: int, user_id: int) -> Search:
    search = db.get(Search, search_id)
    if search is None or search.user_id != user_id:
        raise NotFoundError("Search not found.")
    return search


def _stored(search: Search | None) -> SearchResponse:
    if search is None or search.response_json is None:
        raise NotFoundError("Search not found.")
    return SearchResponse.model_validate(search.response_json)
