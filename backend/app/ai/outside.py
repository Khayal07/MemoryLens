"""Answers from outside the catalog: the model names a title we don't have. It gets a
small catalog row, so it can be saved and voted on, but no embedding, so it never turns
up as search evidence."""

import re
import urllib.parse

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ai.llm_output import Identification
from app.ai.matching import slug
from app.infra.itunes import fetch_song_cover
from app.infra.models import OUTSIDE_PREFIX, Category, Item
from app.infra.omdb import fetch_poster
from app.infra.openlibrary import fetch_book_cover
from app.infra.rawg import fetch_game_image
from app.infra.tmdb import fetch_person_image

SOURCE = "gpt-knowledge"
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
_ROLES = {
    "author", "artist", "band", "song", "singer", "singer-songwriter", "writer",
    "composer", "novel", "book", "film", "movie", "director", "actor", "actress",
}  # fmt: skip


def get_or_create(db: Session, category: Category, named: Identification) -> Item:
    """The stored row for this title. Rows are shared, so a search never rewrites what
    others have saved. It only adds an image that couldn't be found before."""
    external_id = f"{OUTSIDE_PREFIX}{slug(named.title)}"
    stored = select(Item).where(Item.category_id == category.id, Item.external_id == external_id)
    item = db.execute(stored).scalar_one_or_none()
    if item is not None and item.image_url:
        return item
    db.commit()  # frees the connection while the image is looked up
    image_url = find_image(category.key, named)
    if item is not None:
        item.image_url = image_url
        return item
    query = urllib.parse.quote_plus(f"{named.title} {category.display_name}")
    db.execute(
        insert(Item)
        .values(
            category_id=category.id,
            external_id=external_id,
            title=named.title,
            description=named.description or named.detail,
            item_metadata={"source": SOURCE, "detail": named.detail},
            image_url=image_url,
            source_url=f"https://www.google.com/search?q={query}",
        )
        .on_conflict_do_nothing(constraint="uq_item_external")
    )
    return db.execute(stored).scalar_one()


def find_image(category_key: str, named: Identification) -> str | None:
    match category_key:
        case "movies":
            return fetch_poster(named.title, year_in(named.detail), "movie")
        case "tv":
            return fetch_poster(named.title, year_in(named.detail), "series")
        case "songs":
            return fetch_song_cover(named.title, creator_in(named.detail))
        case "books":
            return fetch_book_cover(named.title, creator_in(named.detail))
        case "games":
            return fetch_game_image(named.title)
        case "actors":
            return fetch_person_image(named.title)
    return None


def year_in(detail: str) -> str | None:
    match = _YEAR.search(detail)
    return match.group() if match else None


def creator_in(detail: str) -> str | None:
    """The artist or author in "OneRepublic, 2013" or "1925 / Franz Kafka / author"."""
    for part in re.split(r"[,/]", detail):
        name = part.strip()
        if name and not _YEAR.fullmatch(name) and name.lower() not in _ROLES:
            return name
    return None
