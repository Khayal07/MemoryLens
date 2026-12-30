"""Movies, TV and actors from TMDB. Used when TMDB_API_KEY is set; otherwise the runner
falls back to fixtures."""

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor

import httpx

from app.ai.sentences import shorten
from app.core.config import get_settings
from app.infra.omdb import fetch_poster
from app.ingest.base import NormalizedItem

TMDB_BASE = "https://api.themoviedb.org/3"
IMG_BASE = "https://image.tmdb.org/t/p/w500"
MAX_ROLES = 6

# Movies and TV are ranked by all-time vote count: "popular" changes daily, so classics
# drop out of the catalog between ingests. People have no vote count.
_CONFIG = {
    "movies": {
        "path": "/discover/movie",
        "sort_by": "vote_count.desc",
        "title": "title",
        "date": "release_date",
    },
    "tv": {
        "path": "/discover/tv",
        "sort_by": "vote_count.desc",
        "title": "name",
        "date": "first_air_date",
    },
    "actors": {"path": "/person/popular", "sort_by": None, "title": "name", "date": None},
}

# TMDB category → OMDb `type` for the poster fallback (person has no OMDb equivalent).
_OMDB_KIND = {"movies": "movie", "tv": "series"}


class TMDBAdapter:
    def __init__(self, category_key: str) -> None:
        if category_key not in _CONFIG:
            raise ValueError(f"TMDB adapter does not handle category '{category_key}'")
        self.category_key = category_key
        self._cfg = _CONFIG[category_key]
        self._key = get_settings().tmdb_api_key

    def fetch(self, limit: int = 200) -> Iterable[NormalizedItem]:
        if not self._key:
            raise RuntimeError("TMDB_API_KEY is not set")
        params = {"api_key": self._key}
        if self._cfg["sort_by"]:
            params["sort_by"] = self._cfg["sort_by"]
        fetched = 0
        page = 1
        with httpx.Client(timeout=20.0) as client:
            while fetched < limit:
                resp = client.get(
                    f"{TMDB_BASE}{self._cfg['path']}", params={**params, "page": page}
                )
                resp.raise_for_status()
                results = resp.json().get("results", [])
                if not results:
                    break
                results = results[: limit - fetched]
                if self.category_key == "actors":
                    results = self._with_credits(client, results)
                for row in results:
                    item = self._normalize(row)
                    if item:
                        yield item
                        fetched += 1
                page += 1

    def _with_credits(self, client: httpx.Client, people: list[dict]) -> list[dict]:
        """The list only names three titles per person. The roles are on their own page."""
        details = self._details(client, [person["id"] for person in people])
        return [{**person, **more} for person, more in zip(people, details, strict=True)]

    def _details(self, client: httpx.Client, ids: list) -> list[dict]:
        def get(tmdb_id) -> dict:
            params = {"api_key": self._key, "append_to_response": "combined_credits"}
            resp = client.get(f"{TMDB_BASE}/{_route(self.category_key)}/{tmdb_id}", params=params)
            if resp.status_code == 404:
                return {}  # removed from TMDB; the catalog keeps what it has
            resp.raise_for_status()
            return resp.json()

        with ThreadPoolExecutor(8) as pool:
            return list(pool.map(get, ids))

    def refresh(self, external_ids: list[str]) -> Iterable[NormalizedItem]:
        ids = [external_id.removeprefix("tmdb:") for external_id in external_ids]
        with httpx.Client(timeout=20.0) as client:
            rows = self._details(client, ids)
        for item in map(self._normalize, rows):
            if item and item.description:  # never replace a text by nothing
                yield item

    def _normalize(self, row: dict) -> NormalizedItem | None:
        title = row.get(self._cfg["title"])
        if not title:
            return None
        if self.category_key == "actors":
            roles = best_roles(row)
            description = describe_actor(row.get("biography"), roles)
            poster = row.get("profile_path")
            metadata = {"known_for": [_title(role) for role in roles[:3]]}
        else:
            description = row.get("overview") or ""
            poster = row.get("poster_path")
            year = (row.get(self._cfg["date"]) or "")[:4]
            metadata = {"year": year, "popularity": row.get("popularity")}

        if poster:
            image_url = f"{IMG_BASE}{poster}"
        elif self.category_key in _OMDB_KIND:
            # TMDb had no poster for this movie/series — try OMDb by title + year.
            image_url = fetch_poster(title, year, _OMDB_KIND[self.category_key])
        else:
            image_url = None

        return NormalizedItem(
            external_id=f"tmdb:{row['id']}",
            title=title,
            description=description,
            image_url=image_url,
            source_url=f"https://www.themoviedb.org/{_route(self.category_key)}/{row['id']}",
            metadata=metadata,
        )


def best_roles(person: dict) -> list[dict]:
    """The credits an actor is known for: one per character, without small parts."""
    roles: dict[str, dict] = {}
    credits = person.get("combined_credits", {}).get("cast", [])
    for credit in sorted(credits, key=lambda c: c.get("vote_count") or 0, reverse=True):
        character = (credit.get("character") or "").split(" / ")[0].strip()
        minor = (credit.get("order") or 0) > 15 or (credit.get("episode_count") or 99) < 5
        if character and not minor and "Self" not in character:
            roles.setdefault(character, {**credit, "character": character})
    return list(roles.values())[:MAX_ROLES]


def describe_actor(biography: str | None, roles: list[dict]) -> str:
    """People remember an actor by a role: "the one who played Neo". So the text names the
    best known characters, each with the first sentence about that title."""
    sentences = [shorten(biography, 200)] if biography else []
    for role in roles:
        year = (role.get("release_date") or role.get("first_air_date") or "")[:4]
        plot = shorten(role["overview"], 220) if role.get("overview") else ""
        sentences.append(f"{role['character']} in {_title(role)} ({year}). {plot}".strip())
    return " ".join(sentences)


def _title(credit: dict) -> str:
    return credit.get("title") or credit.get("name") or ""


def _route(category_key: str) -> str:
    return {"movies": "movie", "tv": "tv", "actors": "person"}[category_key]
