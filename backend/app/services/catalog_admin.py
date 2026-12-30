"""Admin catalog operations — diagnose and seed the catalog in an environment
without shell access (e.g. Railway). Guarded by X-Admin-Token in the API layer."""

import structlog
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infra.itunes import fetch_song_cover
from app.infra.models import OUTSIDE_PREFIX, Category, Item, ItemEmbedding

log = structlog.get_logger()


def catalog_stats(db: Session) -> dict:
    """Per-category counts, to see whether a deployed catalog is empty or incomplete."""
    rows = db.execute(
        select(
            Category.key,
            Category.display_name,
            func.count(Item.id).label("items"),
            func.count(ItemEmbedding.item_id).label("with_embedding"),
            func.count(Item.image_url).label("with_image"),
            func.count(Item.id)
            .filter(Item.external_id.startswith(OUTSIDE_PREFIX))
            .label("gpt_rows"),
        )
        .outerjoin(Item, Item.category_id == Category.id)
        .outerjoin(ItemEmbedding, ItemEmbedding.item_id == Item.id)
        .group_by(Category.id)
        .order_by(Category.key)
    ).mappings()
    categories = [dict(row) for row in rows]
    return {"total_items": sum(c["items"] for c in categories), "categories": categories}


def backfill_song_covers(db: Session) -> dict:
    """Fill missing iTunes cover art for song rows. Mirrors scripts/backfill_song_covers."""
    rows = (
        db.execute(
            select(Item)
            .join(Category, Category.id == Item.category_id)
            .where(Category.key == "songs", Item.image_url.is_(None))
        )
        .scalars()
        .all()
    )
    filled = 0
    for item in rows:
        artist = (item.item_metadata or {}).get("artist")
        cover = fetch_song_cover(item.title, artist)
        if cover:
            item.image_url = cover
            filled += 1
    db.commit()
    log.info("admin.backfill_song_covers", scanned=len(rows), filled=filled)
    return {"scanned": len(rows), "filled": filled}
