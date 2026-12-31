"""Posters from OMDb, for films and series TMDB has no poster for. Needs OMDB_API_KEY."""

from app.core.config import get_settings
from app.infra.http import get_json

OMDB_BASE = "https://www.omdbapi.com/"


def fetch_poster(title: str, year: str | None = None, kind: str = "movie") -> str | None:
    """`kind` is "movie" or "series". A wrong year makes OMDb miss, so a lookup that
    fails with a year is repeated without it."""
    key = get_settings().omdb_api_key
    if not key or not title:
        return None
    poster = _lookup(key, title, year, kind)
    if poster is None and year:
        poster = _lookup(key, title, None, kind)
    return poster


def _lookup(key: str, title: str, year: str | None, kind: str) -> str | None:
    params = {"t": title, "apikey": key, "type": kind}
    if year:
        params["y"] = year
    poster = get_json(OMDB_BASE, params).get("Poster")
    return poster if poster and poster != "N/A" else None
