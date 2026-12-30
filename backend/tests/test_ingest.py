"""Ingestion tests that need no network and no torch — they exercise fixture
loading, normalization and adapter selection only."""

import pytest

from app.domain.categories import CATEGORY_KEYS
from app.ingest.base import NormalizedItem
from app.ingest.fixture_adapter import FixtureAdapter
from app.ingest.openlibrary import normalize
from app.ingest.registry import get_adapter
from app.ingest.tmdb import TMDBAdapter, describe_actor


@pytest.mark.parametrize("key", sorted(CATEGORY_KEYS))
def test_every_category_has_a_nonempty_fixture(key: str) -> None:
    items = list(FixtureAdapter(key).fetch())
    assert items, f"fixture for '{key}' is empty"
    for item in items:
        assert item.external_id
        assert item.title
        assert isinstance(item.metadata, dict)


def test_embedding_text_combines_title_and_description() -> None:
    item = NormalizedItem(external_id="x", title="Title", description="A plot.")
    assert item.embedding_text() == "Title. A plot."


def test_embedding_text_folds_in_song_artist() -> None:
    # Songs carry an artist so "<lyric> by <artist>" memories match; the artist lands
    # in both the embedding and the keyword tsvector.
    item = NormalizedItem(
        external_id="s", title="Bohemian Rhapsody", description="An operatic rock epic.",
        metadata={"artist": "Queen"},
    )
    assert item.embedding_text() == "Bohemian Rhapsody. Queen. An operatic rock epic."


def test_embedding_text_without_artist_is_unchanged() -> None:
    item = NormalizedItem(
        external_id="m", title="Title", description="A plot.", metadata={"year": 1999}
    )
    assert item.embedding_text() == "Title. A plot."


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


@pytest.mark.parametrize(
    ("title", "english", "expected"),
    [
        ("Die Verwandlung", "Metamorphosis", "Metamorphosis"),
        ("Romeo and Juliet", "The Tragedy of Romeo and Juliet", "Romeo and Juliet"),
        ("1984", "Nineteen Eighty-Four", "1984"),
    ],
)
def test_a_book_goes_by_its_english_name(title, english, expected):
    editions = {"docs": [{"title": english, "language": ["eng"]}]}
    assert _book(title=title, editions=editions).title == expected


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
    person = {"biography": "He is an actor.", "combined_credits": {"cast": cast}}
    assert describe_actor(person) == (
        "He is an actor. Neo in The Matrix (1999). A hacker wakes up. "
        "John Wick in John Wick (2014)."
    )


def test_an_actor_without_known_roles_has_no_text():
    assert describe_actor({"biography": "", "combined_credits": {"cast": []}}) == ""
