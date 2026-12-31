"""Key art from RAWG for games that aren't in the catalog. Needs RAWG_API_KEY."""

from app.core.config import get_settings
from app.infra.http import get_json

SEARCH_URL = "https://api.rawg.io/api/games"


def fetch_game_image(name: str) -> str | None:
    key = get_settings().rawg_api_key
    if not key or not name:
        return None
    data = get_json(SEARCH_URL, {"key": key, "search": name, "page_size": 3})
    for row in data.get("results", []):
        if image := row.get("background_image"):
            return image
    return None
