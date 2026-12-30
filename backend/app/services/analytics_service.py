"""Usage figures for one user. Queries are private, so nothing here spans accounts."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infra.models import (
    OUTSIDE_PREFIX,
    Category,
    Item,
    ResultFeedback,
    Search,
    SearchResult,
)
from app.schemas.analytics import AnalyticsOverview, LabelCount


def overview(db: Session, user_id: int) -> AnalyticsOverview:
    mine = Search.user_id == user_id
    week_ago = datetime.now(UTC) - timedelta(days=7)
    total, last_7d = db.execute(
        select(func.count(), func.count().filter(Search.created_at >= week_ago)).where(mine)
    ).one()

    # Answers from outside the catalog don't count as grounded.
    is_catalog = ~Item.external_id.startswith(OUTSIDE_PREFIX)
    avg_confidence, grounded = db.execute(
        select(
            func.avg(SearchResult.confidence).filter(SearchResult.rank == 0),
            func.count(SearchResult.search_id.distinct()).filter(
                SearchResult.rank == 0, is_catalog
            ),
        )
        .join(Search, Search.id == SearchResult.search_id)
        .join(Item, Item.id == SearchResult.item_id)
        .where(mine)
    ).one()

    upvotes, downvotes = db.execute(
        select(
            func.count().filter(ResultFeedback.vote == 1),
            func.count().filter(ResultFeedback.vote == -1),
        ).where(ResultFeedback.user_id == user_id)
    ).one()

    by_category = db.execute(
        select(Category.key, func.count())
        .join(Search, Search.category_id == Category.id)
        .where(mine)
        .group_by(Category.key)
        .order_by(func.count().desc(), Category.key)
    ).all()
    top_queries = db.execute(
        select(Search.raw_query, func.count())
        .where(mine)
        .group_by(Search.raw_query)
        .order_by(func.count().desc(), func.max(Search.created_at).desc())
        .limit(8)
    ).all()

    return AnalyticsOverview(
        total_searches=total,
        searches_last_7d=last_7d,
        avg_confidence=round(avg_confidence or 0.0, 1),
        grounded_searches=grounded,
        freeform_only_searches=total - grounded,
        upvotes=upvotes,
        downvotes=downvotes,
        by_category=[LabelCount(label=key, count=n) for key, n in by_category],
        top_queries=[LabelCount(label=query, count=n) for query, n in top_queries],
    )
