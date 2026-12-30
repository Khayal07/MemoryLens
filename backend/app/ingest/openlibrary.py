"""Books from Open Library, which needs no key: the most read works of ten subjects."""

import json
import re
from collections.abc import Iterable
from itertools import batched

import httpx

from app.ai.language import is_english_text
from app.ai.sentences import shorten
from app.ingest.base import NormalizedItem

BASE_URL = "https://openlibrary.org"
COVER_URL = "https://covers.openlibrary.org/b/id/{cover}-M.jpg"
MAX_TEXT = 900
BATCH = 50

# Breadth across the subjects people most often half-remember.
SUBJECTS = [
    "fantasy",
    "science_fiction",
    "mystery",
    "thriller",
    "romance",
    "horror",
    "historical_fiction",
    "adventure",
    "young_adult",
    "classic_literature",
]
# Untranslated, or simply wrong, at Open Library.
TITLES = {
    "/works/OL1089297W": "The Prince",
    "/works/OL10263W": "The Little Prince",
    "/works/OL20019347W": "Before the Coffee Gets Cold",
    "/works/OL27297240W": "Hunting Adeline",
    "/works/OL36287W": "The Count of Monte Cristo",
    "/works/OL492646W": "The Sea of Monsters",
}
_FOREIGN_TITLE = re.compile(
    r"[^\W\d_a-zA-Z]|^(?:das|der|die|el|il|la|las|le|les|los|o|un|una|une) ", re.I
)
_NOTES = re.compile(r"\n\s*(?:-{3,}|\*{3,}|_{3,})|(?<=[.!?\n])\s*source:|[(\[]+source\b", re.I)
FIELDS = (
    "key,title,author_name,first_publish_year,cover_i,subject,first_sentence,"
    "editions,editions.title,editions.language"
)


class OpenLibraryAdapter:
    category_key = "books"

    def fetch(self, limit: int = 500) -> Iterable[NormalizedItem]:
        docs: dict[str, dict] = {}
        with _client() as client:
            for subject in SUBJECTS:
                size = max(20, limit // len(SUBJECTS))
                found = _search(client, subject=subject, limit=size, sort="readinglog")
                docs = {**found, **docs}
            yield from _with_descriptions(client, list(docs.values())[:limit])

    def refresh(self, external_ids: list[str]) -> Iterable[NormalizedItem]:
        keys = [external_id.removeprefix("ol:") for external_id in external_ids]
        with _client() as client:
            for batch in batched(keys, BATCH):
                either = " OR ".join(f'"{key}"' for key in batch)
                docs = _search(client, q=f"key:({either})", limit=BATCH)
                yield from _with_descriptions(client, list(docs.values()))


def _client() -> httpx.Client:
    return httpx.Client(timeout=30.0, headers={"User-Agent": "MemoryLens/0.1"})


def _get(client: httpx.Client, path: str, params: dict) -> dict:
    resp = client.get(f"{BASE_URL}{path}", params=params)
    resp.raise_for_status()
    return resp.json()


def _search(client: httpx.Client, **params) -> dict[str, dict]:
    found = _get(client, "/search.json", {**params, "fields": FIELDS, "lang": "en"})
    return {doc["key"]: doc for doc in found["docs"] if doc.get("title")}


def _with_descriptions(client: httpx.Client, docs: list[dict]) -> Iterable[NormalizedItem]:
    """The search doesn't return descriptions, but works can be fetched many at a time."""
    for batch in batched(docs, BATCH):
        keys = json.dumps([doc["key"] for doc in batch])
        works = _get(client, "/api/get_many", {"keys": keys}).get("result", {})
        for doc in batch:
            yield normalize(doc, works.get(doc["key"], {}).get("description"))


def normalize(doc: dict, description: str | dict | None) -> NormalizedItem:
    author = next(iter(doc.get("author_name") or []), None)
    subjects = (doc.get("subject") or [])[:5]
    if isinstance(description, dict):
        description = description.get("value")
    first_sentence = next(iter(doc.get("first_sentence") or []), "")
    # The search models only know English.
    text = next((t for t in (clean(description or ""), first_sentence) if is_english_text(t)), "")
    parts = [text if not text or text[-1] in '.!?…”"' else f"{text}."]
    if not text and subjects:
        parts.append(f"Themes: {', '.join(subjects)}.")
    if author:
        parts.append(f"A book by {author}.")
    cover = doc.get("cover_i")
    return NormalizedItem(
        external_id=f"ol:{doc['key']}",
        title=english_title(doc),
        description=" ".join(filter(None, parts)),
        image_url=COVER_URL.format(cover=cover) if cover else None,
        source_url=f"{BASE_URL}{doc['key']}",
        metadata={"author": author, "year": doc.get("first_publish_year"), "subjects": subjects},
    )


def english_title(doc: dict) -> str:
    """Works are listed under their original title ("Die Verwandlung"), but people remember
    the name of the English edition. An English title is kept: editions of the same book
    can be called anything."""
    title = TITLES.get(doc["key"], doc["title"])
    edition = next(iter(doc.get("editions", {}).get("docs", [])), {})
    if _FOREIGN_TITLE.search(title) and edition.get("language") == ["eng"]:
        return re.sub(r"\s*\([^)]*\)$", "", edition["title"])
    return title


def clean(description: str) -> str:
    """Plain text without markdown, source notes and the list of editions at the end."""
    text = _NOTES.split(description)[0]
    text = re.sub(r"^From \[[^\]]*\]\([^)]*\):?", "", text.strip())
    text = re.sub(r"^\s*\[\d+\]:.*$", "", text, flags=re.M)
    text = re.sub(r"\[([^\]]*)\](?:\([^)]*\)|\[\d+\])", r"\1", text)
    text = re.sub(r"https?://\S+|\[\d+\]|[*_`#\\]+", "", text)
    text = " ".join(text.split())
    return shorten(text, MAX_TEXT) if text else ""
