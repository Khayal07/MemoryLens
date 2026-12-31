"""Ingestion tests that need no network and no local models — they exercise fixture
loading, normalization and adapter selection only."""

import pytest

from app.ai.types import catalog_text
from app.domain.categories import CATEGORY_KEYS
from app.ingest.fixture_adapter import FixtureAdapter
from app.ingest.openlibrary import clean, english_title, normalize
from app.ingest.registry import get_adapter
from app.ingest.runner import REFRESHABLE
from app.ingest.tmdb import TMDBAdapter, best_roles, describe_actor


@pytest.mark.parametrize("key", sorted(CATEGORY_KEYS))
def test_every_category_has_a_nonempty_fixture(key: str) -> None:
    items = list(FixtureAdapter(key).fetch())
    assert items, f"fixture for '{key}' is empty"
    for item in items:
        assert item.external_id
        assert item.title
        assert isinstance(item.metadata, dict)


def test_the_search_models_read_the_artist_too() -> None:
    assert catalog_text("Title", "A plot.", {"year": 1999}) == "Title. A plot."
    song = catalog_text("Hallelujah", "A folk ballad.", {"artist": "Leonard Cohen"})
    assert song == "Hallelujah. Leonard Cohen. A folk ballad."


def test_fixture_source_forces_fixture_adapter() -> None:
    assert isinstance(get_adapter("movies", source="fixture"), FixtureAdapter)


def test_auto_falls_back_to_fixture_without_api_key() -> None:
    # No TMDB key in the test env → auto should choose fixtures even for movies.
    assert isinstance(get_adapter("movies", source="auto"), FixtureAdapter)


def test_limit_is_respected() -> None:
    items = list(FixtureAdapter("movies").fetch(limit=2))
    assert len(items) == 2


def test_movies_fixture_includes_verification_title() -> None:
    titles = {i.title for i in FixtureAdapter("movies").fetch()}
    assert "12 Angry Men" in titles


def test_tmdb_ranks_movies_by_votes(monkeypatch) -> None:
    calls = []

    class _Resp:
        def raise_for_status(self) -> None:
            pass

        def json(self) -> dict:
            row = {"id": 389, "title": "12 Angry Men", "overview": "A jury.", "poster_path": "/p"}
            return {"results": [row] if len(calls) == 1 else []}

    def fake_get(self, url, params=None):
        calls.append((url, params))
        return _Resp()

    monkeypatch.setattr("httpx.Client.get", fake_get)
    adapter = TMDBAdapter("movies")
    adapter._key = "test"

    items = list(adapter.fetch(limit=5))

    assert [i.external_id for i in items] == ["tmdb:389"]
    assert calls[0][0].endswith("/discover/movie")
    assert calls[0][1]["sort_by"] == "vote_count.desc"


# --- books ---------------------------------------------------------------------------------


def _book(description=None, **doc):
    base = {"key": "/works/OL1W", "title": "Dracula", "author_name": ["Bram Stoker"]}
    return normalize({**base, **doc}, description)


def test_a_book_is_described_by_its_plot():
    text = "A **count** leaves [his castle](https://x.example) for the city of London.[2]"
    notes = "\n\n([source][1])\n\n[1]: https://y.example\n----------\nAlso contained in: Omnibus"
    item = _book({"value": text + notes})
    assert item.external_id == "ol:/works/OL1W"
    assert item.description == (
        "A count leaves his castle for the city of London. A book by Bram Stoker."
    )


def test_a_source_of_something_is_not_a_source_note():
    text = "The spice is the source of all power in the empire"
    assert _book(text).description == f"{text}. A book by Bram Stoker."


def test_without_an_english_description_the_themes_are_used():
    french = "Le roman raconte une histoire de vampires dans un vieux pays lointain."
    item = _book(french, subject=["Horror", "Vampires"])
    assert item.description == "Themes: Horror, Vampires. A book by Bram Stoker."


# --- actors --------------------------------------------------------------------------------


def _role(character, title, votes, **more):
    return {"character": character, "title": title, "vote_count": votes, "order": 0, **more}


def test_an_actor_is_described_by_their_roles():
    cast = [
        _role("John Wick", "John Wick", 20, release_date="2014-10-16"),
        _role("Neo", "The Matrix", 30, release_date="1999-03-31", overview="A hacker wakes up."),
        _role("Neo", "The Matrix Reloaded", 25),
        _role("Self", "A Talk Show", 90),
        _role("Guest", "A Series", 80, episode_count=1),
        _role("Waiter", "A Film", 70, order=40),
    ]
    roles = best_roles({"combined_credits": {"cast": cast}})
    assert describe_actor("He is an actor.", roles) == (
        "He is an actor. Neo in The Matrix (1999). A hacker wakes up. "
        "John Wick in John Wick (2014)."
    )


def test_an_actor_without_known_roles_has_no_text():
    assert describe_actor("", best_roles({"combined_credits": {"cast": []}})) == ""


def _refresh(monkeypatch, category, row):
    monkeypatch.setattr(TMDBAdapter, "_details", lambda *_: [row])
    return list(TMDBAdapter(category).refresh(["tmdb:1"]))


def test_refreshed_actors_keep_their_titles_and_survive_nulls(monkeypatch):
    credit = {"character": "Neo", "title": "The Matrix", "order": None, "episode_count": None}
    person = {"id": 1, "name": "Keanu Reeves", "combined_credits": {"cast": [credit]}}
    [item] = _refresh(monkeypatch, "actors", person)
    assert item.metadata == {"known_for": ["The Matrix"]}


def test_a_refresh_never_replaces_a_text_by_nothing(monkeypatch):
    row = {"id": 1, "title": "M", "overview": None, "poster_path": "/m.jpg"}
    assert _refresh(monkeypatch, "movies", row) == []


def test_everything_refreshable_has_an_adapter_that_can():
    for category in REFRESHABLE:
        assert hasattr(get_adapter(category, "live"), "refresh")


@pytest.mark.parametrize(
    ("title", "edition", "expected"),
    [
        ("Die Verwandlung", "Metamorphosis", "Metamorphosis"),
        ("Le fantôme de l'opéra", "The Phantom of the Opera", "The Phantom of the Opera"),
        ("Il nome della rosa", "The Name of the Rose (with a postscript)", "The Name of the Rose"),
        ("And Then There Were None", "Ten Little Indians", "And Then There Were None"),
        ("1984", "Nineteen Eighty-Four", "1984"),
        ("Diego", "Rivera", "Diego"),
        ("Romeo and Juliet", "The Tragedy of Romeo and Juliet", "Romeo and Juliet"),
    ],
)
def test_only_foreign_titles_are_replaced(title, edition, expected):
    editions = {"docs": [{"title": edition, "language": ["eng"]}]}
    assert english_title({"key": "/works/X", "title": title, "editions": editions}) == expected


def test_a_translation_into_another_language_is_no_english_title():
    editions = {"docs": [{"title": "Marsjanin", "language": ["pol", "eng"]}]}
    doc = {"key": "/works/X", "title": "Der Marsianer", "editions": editions}
    assert english_title(doc) == "Der Marsianer"


def test_only_a_source_note_ends_a_description():
    assert clean("Water is the best resource: whoever has it wins.").endswith("wins.")
    assert clean("He learns the truth about the source: a well.").endswith("a well.")
    assert clean("A whale hunt. (source: Penguin)") == "A whale hunt."
    assert clean("A whale hunt.\nSource: Penguin") == "A whale hunt."
