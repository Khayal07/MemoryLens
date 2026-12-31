"""A search from the request to history, with the pipeline replaced by fixed answers."""

import pytest
from sqlalchemy import func, select

from app.ai import outside
from app.ai.evidence import add_evidence
from app.ai.llm_output import Identification
from app.ai.retriever import HybridRetriever
from app.core.config import get_settings
from app.infra.models import Category, Item, ItemEmbedding
from app.schemas.search import ResultItem, SearchResponse
from app.services import search_service


class FakePipeline:
    def __init__(self, item_ids, degraded=False) -> None:
        self.item_ids = item_ids
        self.degraded = degraded
        self.runs = 0

    def run(self, db, category, query, language=None):
        self.runs += 1
        results = [
            ResultItem(
                item_id=item_id, title=f"Item {item_id}", description="", metadata={},
                confidence=60.0 - rank * 5, breakdown={"rerank": 60.0 - rank * 5},
            )
            for rank, item_id in enumerate(self.item_ids)
        ]  # fmt: skip
        return SearchResponse(
            query=query, category=category, results=results, degraded=self.degraded
        )


@pytest.fixture
def cached(monkeypatch):
    """An in-memory stand-in for the Redis cache."""
    entries = {}
    monkeypatch.setattr(
        search_service.cache, "get_cached",
        lambda c, q, lang: (
            entries[c, q.lower()].model_copy(deep=True) if (c, q.lower()) in entries else None
        ),
    )  # fmt: skip
    monkeypatch.setattr(
        search_service.cache, "set_cached",
        lambda c, q, response, lang: entries.update({(c, q.lower()): response}),
    )  # fmt: skip
    return entries


@pytest.fixture
def use_pipeline(monkeypatch):
    def use(*item_ids, **kwargs) -> FakePipeline:
        fake = FakePipeline(item_ids, **kwargs)
        monkeypatch.setattr(search_service, "get_pipeline", lambda: fake)
        return fake

    return use


def _search(client, auth, query="a sandworm", category="movies"):
    return client.post(
        "/api/v1/search", json={"category": category, "query": query}, headers=auth
    )


def test_a_repeated_search_is_answered_from_the_cache(
    client, sign_up, add_item, use_pipeline, cached
):
    auth, fake = sign_up("alice@example.com"), use_pipeline(add_item("Dune", "tmdb:1"))
    first, second = _search(client, auth).json(), _search(client, auth, "A Sandworm").json()
    assert fake.runs == 1
    assert second["query"] == "A Sandworm"
    assert first["search_id"] != second["search_id"]
    assert len(client.get("/api/v1/searches", headers=auth).json()) == 2


def test_an_answer_without_the_model_is_not_cached(
    client, sign_up, add_item, use_pipeline, cached
):
    auth = sign_up("alice@example.com")
    fake = use_pipeline(add_item("Dune", "tmdb:1"), degraded=True)
    assert _search(client, auth).json()["degraded"]
    _search(client, auth)
    assert fake.runs == 2 and cached == {}


def test_votes_change_the_order_and_a_stored_search_keeps_it(
    client, sign_up, add_item, use_pipeline, cached
):
    auth = sign_up("alice@example.com")
    first, second = add_item("Dune", "tmdb:1"), add_item("Arrakis", "tmdb:2")
    use_pipeline(first, second)
    for voter in ("bob@example.com", "carol@example.com", "dave@example.com"):
        vote = {"item_id": second, "vote": 1}
        assert client.post("/api/v1/feedback", json=vote, headers=sign_up(voter)).is_success

    shown = _search(client, auth).json()
    assert [r["item_id"] for r in shown["results"]] == [second, first]
    token = client.post(f"/api/v1/searches/{shown['search_id']}/share", headers=auth).json()
    assert client.get(f"/api/v1/share/{token['token']}").json() == shown
    assert client.get(f"/api/v1/searches/{shown['search_id']}", headers=auth).json() == shown
    assert "feedback" not in cached["movies", "a sandworm"].results[0].breakdown


def test_only_searches_that_run_use_up_the_daily_quota(
    client, sign_up, add_item, use_pipeline, cached, monkeypatch
):
    monkeypatch.setattr(get_settings(), "search_daily_quota", 1)
    auth = sign_up("alice@example.com")
    use_pipeline(add_item("Dune", "tmdb:1"))
    assert _search(client, auth, "x").status_code == 422
    assert _search(client, auth, category="podcasts").status_code == 404
    assert _search(client, auth).status_code == 200
    assert _search(client, auth).status_code == 200  # cached
    refused = _search(client, auth, "something else")
    assert (refused.status_code, refused.json()["error"]["code"]) == (429, "daily_limit")


# --- titles from outside the catalog -----------------------------------------------------


def _named(**fields) -> Identification:
    return Identification(**{"title": "Obscure Film", "confidence": 0.8, **fields})


@pytest.fixture
def movies(db):
    return db.execute(select(Category).where(Category.key == "movies")).scalar_one()


def test_an_outside_title_is_stored_once_and_never_rewritten(db, movies, monkeypatch):
    monkeypatch.setattr(outside, "find_image", lambda *_: "https://img.example/1.jpg")
    first = outside.get_or_create(db, movies, _named(description="The first text."))
    db.commit()
    again = outside.get_or_create(db, movies, _named(title="Obscure film!", description="Other."))
    assert again.id == first.id
    assert (again.title, again.description) == ("Obscure Film", "The first text.")
    assert first.item_metadata["source"] == outside.SOURCE
    assert "Obscure+Film+Movies" in first.source_url


def test_a_missing_image_is_found_later(db, movies, monkeypatch):
    monkeypatch.setattr(outside, "find_image", lambda *_: None)
    assert outside.get_or_create(db, movies, _named()).image_url is None
    db.commit()
    monkeypatch.setattr(outside, "find_image", lambda *_: "https://img.example/1.jpg")
    assert outside.get_or_create(db, movies, _named()).image_url == "https://img.example/1.jpg"


def test_titles_are_found_only_among_searchable_items(db, movies, add_item):
    retriever = HybridRetriever.__new__(HybridRetriever)  # without loading the models
    item_id = add_item("Dune", "tmdb:1")
    assert retriever.find_by_title(db, movies.id, "dune") is None
    db.add(ItemEmbedding(item_id=item_id, embedding=[0.0] * 383 + [1.0]))
    db.commit()
    assert retriever.find_by_title(db, movies.id, "dune").id == item_id
    assert db.get(Item, item_id).title == "Dune"


# --- keyword search ----------------------------------------------------------------------


def test_any_word_is_enough_and_ties_have_a_fixed_order(db, movies, add_item):
    for n, title in enumerate(["Man at home", "Woman at sea", "Man on a train"], 1):
        tsv = func.to_tsvector("english", title)
        item_id = add_item(title, f"t:{n}")
        db.add(ItemEmbedding(item_id=item_id, embedding=[1.0] + [0.0] * 383, search_tsv=tsv))
    db.commit()
    retriever = HybridRetriever.__new__(HybridRetriever)
    retriever.top_keyword = 10
    found = retriever._keyword_search(db, movies.id, "the man with an umbrella")
    assert [item.title for item, _ in found] == ["Man at home", "Man on a train"]
    assert retriever._keyword_search(db, movies.id, "' | & !!") == []


# --- evidence ----------------------------------------------------------------------------


class WordEmbedder:
    """Texts are close when they share words, which is enough to test the pairing."""

    WORDS = ["fish", "taken", "father", "ocean", "crosses"]

    def embed_texts(self, texts):
        return [[float(w in t.lower()) / 2 for w in self.WORDS] for t in texts]

    def embed_query(self, memory):
        return self.embed_texts([memory])[0]


def _evidence(db, memory, description):
    result = ResultItem(item_id=1, title="Finding Nemo", description=description, confidence=50)
    add_evidence(db, WordEmbedder(), memory, [result])
    return result.evidence


NEMO = "A fish is suddenly taken. His father Marlin searches the ocean."


def test_each_part_is_paired_with_the_closest_sentence(db):
    first, second = _evidence(db, "a little fish gets taking, his father crosses the ocean", NEMO)
    assert (first.said, first.found) == ("a little fish gets taking", "A fish is suddenly taken.")
    assert second.found == "His father Marlin searches the ocean."
    assert second.closeness == 0.5
    # As the keyword search sees it: "his" and "the" don't count.
    assert [(w.said, w.found) for w in second.shared] == [("father", "father"), ("ocean", "ocean")]


def test_no_text_means_no_evidence(db):
    assert _evidence(db, "a little fish gets taken", "") == []


# --- the map -----------------------------------------------------------------------------


def test_the_map_shows_only_the_best_match_of_a_search(
    client, sign_up, add_item, use_pipeline, cached
):
    auth = sign_up("alice@example.com")
    use_pipeline(add_item("Dune", "tmdb:1"), add_item("Arrakis", "tmdb:2"))
    _search(client, auth)
    nodes = client.get("/api/v1/constellation", headers=auth).json()["nodes"]
    assert [(n["title"], n["seen_count"]) for n in nodes] == [("Dune", 1)]


def test_saved_items_stay_on_the_map_after_many_searches(
    client, sign_up, add_item, add_search, monkeypatch
):
    monkeypatch.setattr("app.services.constellation_service._MAX_NODES", 2)
    auth = sign_up("alice@example.com")
    saved = add_item("Saved", "tmdb:1")
    for n in range(3):
        add_search(1, f"memory {n}", add_item(f"Found {n}", f"tmdb:1{n}"))
    made = client.post("/api/v1/collections", json={"name": "List"}, headers=auth).json()
    path = f"/api/v1/collections/{made['id']}/items"
    assert client.post(path, json={"item_id": saved}, headers=auth).status_code == 204
    nodes = client.get("/api/v1/constellation", headers=auth).json()["nodes"]
    assert [n["title"] for n in nodes][0] == "Saved" and len(nodes) == 2
