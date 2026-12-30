"""Profile photos from TMDB for people who aren't in the catalog. Needs TMDB_API_KEY."""

from app.core.config import get_settings
from app.infra.http import get_json

SEARCH_URL = "https://api.themoviedb.org/3/search/person"
IMG_BASE = "https://image.tmdb.org/t/p/w500"


def fetch_person_image(name: str) -> str | None:
    key = get_settings().tmdb_api_key
    if not key or not name:
        return None
    for row in get_json(SEARCH_URL, {"api_key": key, "query": name}).get("results", []):
        if path := row.get("profile_path"):
            return f"{IMG_BASE}{path}"
    return None
