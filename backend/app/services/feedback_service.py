"""Result feedback: users vote a grounded result up/down. Votes become a small,
bounded, item-level popularity signal that nudges confidence/order on future
searches — a lightweight learning-to-rank, never overriding the model wholesale."""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationError
from app.infra.models import Item, ResultFeedback, Search
from app.schemas.search import SearchResponse

# Each net vote shifts confidence by this much, capped at ±MAX_DELTA points.
_VOTE_WEIGHT = 2.0
_MAX_DELTA = 8.0


def record_vote(
    db: Session, user_id: int, search_id: int | None, item_id: int, vote: int
) -> None:
    if vote not in (-1, 1):
        raise ValidationError("Vote must be +1 or -1.")
    if db.get(Item, item_id) is None:
        raise NotFoundError("Item not found.")
    # Attach the vote to a search only when it exists AND belongs to this user —
    # otherwise detach it (record the vote, drop the foreign/unknown search link).
    # Prevents a user from tying feedback to someone else's search.
    if search_id is not None:
        search = db.get(Search, search_id)
        if search is None or search.user_id != user_id:
            search_id = None

    existing = db.execute(
        select(ResultFeedback).where(
            ResultFeedback.user_id == user_id, ResultFeedback.item_id == item_id
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.vote = vote
        existing.search_id = search_id
    else:
        db.add(
            ResultFeedback(
                user_id=user_id, search_id=search_id, item_id=item_id, vote=vote
            )
        )
    db.commit()


def get_item_scores(db: Session, item_ids: Sequence[int]) -> dict[int, int]:
    if not item_ids:
        return {}
    rows = db.execute(
        select(ResultFeedback.item_id, func.coalesce(func.sum(ResultFeedback.vote), 0))
        .where(ResultFeedback.item_id.in_(item_ids))
        .group_by(ResultFeedback.item_id)
    ).all()
    return {item_id: int(total) for item_id, total in rows}


def apply_feedback(db: Session, response: SearchResponse) -> None:
    """Nudge results by their votes. Only an item with votes can change its place."""
    results = response.results
    scores = get_item_scores(db, [r.item_id for r in results])
    for voted in list(results):
        net = scores.get(voted.item_id)
        if not net:
            continue
        delta = max(-_MAX_DELTA, min(_MAX_DELTA, net * _VOTE_WEIGHT))
        voted.breakdown = {**(voted.breakdown or {}), "feedback": delta}
        voted.confidence = round(min(100.0, max(0.0, voted.confidence + delta)), 1)
        i = results.index(voted)
        while delta > 0 and i > 0 and results[i - 1].confidence < voted.confidence:
            results[i - 1], results[i] = results[i], results[i - 1]
            i -= 1
        while delta < 0 and i + 1 < len(results) and results[i + 1].confidence > voted.confidence:
            results[i + 1], results[i] = results[i], results[i + 1]
            i += 1
