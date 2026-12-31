"""The categories, used by the first migration and the API. A new one needs an entry here, an
ingestion adapter and an image lookup in app/ai/outside.py."""

CATEGORIES: list[dict] = [
    {"key": "movies", "display_name": "Movies"},
    {"key": "tv", "display_name": "TV Series"},
    {"key": "songs", "display_name": "Songs"},
    {"key": "books", "display_name": "Books"},
    {"key": "games", "display_name": "Games"},
    {"key": "actors", "display_name": "Actors"},
]

CATEGORY_KEYS: set[str] = {c["key"] for c in CATEGORIES}
