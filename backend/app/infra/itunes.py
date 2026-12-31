"""Album art from iTunes Search for songs that aren't in the catalog. Needs no key."""

from app.infra.http import get_json

ITUNES_BASE = "https://itunes.apple.com/search"


def fetch_song_cover(title: str, artist: str | None = None) -> str | None:
    if not title:
        return None
    term = f"{title} {artist}" if artist else title
    data = get_json(ITUNES_BASE, {"term": term, "entity": "song", "limit": 1})
    for row in data.get("results", []):
        if art := row.get("artworkUrl100"):
            return art.replace("100x100bb", "600x600bb")  # the thumbnail URL upscales
    return None
