"""The categories, used by the seed migration and the API. A new one needs an entry here, an
ingestion adapter and an image lookup in app/ai/outside.py."""

CATEGORIES: list[dict] = [
    {"key": "movies", "display_name": "Movies", "config": {"icon": "🎬"}},
    {"key": "tv", "display_name": "TV Series", "config": {"icon": "📺"}},
    {"key": "songs", "display_name": "Songs", "config": {"icon": "🎵"}},
    {"key": "books", "display_name": "Books", "config": {"icon": "📚"}},
    {"key": "games", "display_name": "Games", "config": {"icon": "🎮"}},
    {"key": "actors", "display_name": "Actors", "config": {"icon": "👤"}},
]

CATEGORY_KEYS: set[str] = {c["key"] for c in CATEGORIES}
