"""Book covers from OpenLibrary for books that aren't in the catalog. Needs no key."""

from app.infra.http import get_json

SEARCH_URL = "https://openlibrary.org/search.json"
COVER_URL = "https://covers.openlibrary.org/b/id/{cover}-L.jpg"


def fetch_book_cover(title: str, author: str | None = None) -> str | None:
    if not title:
        return None
    params = {"title": title, "fields": "cover_i", "limit": 3}
    if author:
        params["author"] = author
    for doc in get_json(SEARCH_URL, params).get("docs", []):
        if cover := doc.get("cover_i"):
            return COVER_URL.format(cover=cover)
    return None
