"""The search pipeline with local fakes: no models, network or database."""

import json
import threading
from types import SimpleNamespace

import pytest

from app.ai import outside, pipeline
from app.ai.llm import LLMError
from app.ai.pipeline import SearchPipeline
from app.ai.prompts import clarify, hyde, identify, reasoning, song_guess, translate
from app.ai.types import Candidate
from app.core.config import Settings
from app.infra.models import Item

PROMPTS = {
    "reason": reasoning.SYSTEM_PROMPT,
    "name": identify.SYSTEM_PROMPT,
    "question": clarify.SYSTEM_PROMPT,
    "song": song_guess.SYSTEM_PROMPT,
    "translate": translate.SYSTEM_PROMPT,
    "hyde": hyde.SYSTEM_PROMPT,
}


def _filled(prompt: str) -> set[str]:
    """The system prompt as it is sent. The JSON example in some of them isn't a template."""
    try:
        return {prompt, *(prompt.format(category=name) for name in ("Movies", "Songs", "Games"))}
    except KeyError:
        return {prompt}


class FakeLLM:
    """Answers each kind of call from `replies`; a kind without a reply fails."""

    def __init__(self, **replies) -> None:
        self.replies = replies
        self.calls: list[tuple[str, str, str | None]] = []

    def _answer(self, system: str, user: str, model: str | None = None) -> str:
        kind = next(k for k, prompt in PROMPTS.items() if system in _filled(prompt))
        self.calls.append((kind, user, model))
        reply = self.replies.get(kind)
        if isinstance(reply, list):
            reply = reply.pop(0)
        if reply is None:
            raise LLMError("provider down")
        return reply if isinstance(reply, str) else json.dumps(reply)

    def complete_json(self, system, user, model=None):
        return self._answer(system, user, model)

    def complete_text(self, system, user):
        return self._answer(system, user)

    def count(self, kind: str) -> int:
        return sum(call[0] == kind for call in self.calls)


class FakeRetriever:
    def __init__(self, found=(), in_catalog=None) -> None:
        self.found = list(found)
        self.in_catalog = in_catalog
        self.searches: list[tuple[str, str]] = []
        self.embedder = None

    def count(self, db, category_id):
        return 713

    def search(self, db, category_id, query, k=30, embed_text=None):
        self.searches.append((query, embed_text))
        return self.found

    def find_by_title(self, db, category_id, title):
        return self.in_catalog


class ByScore:
    def rerank(self, query, candidates):
        return sorted(candidates, key=lambda c: c.rerank_score, reverse=True)


class FakeDB:
    def __init__(self, category="movies") -> None:
        self.category = SimpleNamespace(id=1, key=category, display_name=category.capitalize())

    def execute(self, _stmt):
        return SimpleNamespace(scalar_one=lambda: self.category)

    def commit(self):
        pass


@pytest.fixture(autouse=True)
def stored(monkeypatch):
    """Titles from outside the catalog, instead of rows in the database."""
    titles = []

    def get_or_create(db, category, named):
        titles.append(named.title)
        return Item(
            id=900, title=named.title, description=named.description or named.detail,
            item_metadata={"source": outside.SOURCE, "detail": named.detail},
        )  # fmt: skip

    monkeypatch.setattr(pipeline.outside, "get_or_create", get_or_create)
    monkeypatch.setattr(pipeline, "add_evidence", lambda *_: None)
    return titles


def candidate(item_id=1, title="Titanic", rerank=0.0, retrieval=0.02) -> Candidate:
    return Candidate(
        item_id, title, f"About {title}.", retrieval_score=retrieval, rerank_score=rerank
    )


def rated(*ratings, mismatch=None) -> dict:
    matches = [{"item_id": i, "reason": "It fits.", "rating": r} for i, r in ratings]
    return {"matches": matches, "category_mismatch": mismatch}


def named(title="Counting Stars", confidence=0.82, **fields) -> dict:
    return {
        "title": title, "detail": "OneRepublic, 2013", "description": "A 2013 anthem.",
        "reason": "The words match.", "confidence": confidence,
        "confidence_reason": "Exact lyrics.", **fields,
    }  # fmt: skip


def search(
    llm, found=(), category="movies", memory="a ship that sinks", language=None,
    retriever=None, **settings,
):  # fmt: skip
    defaults = {"translate_enabled": False, "song_guess_enabled": False}
    retriever = retriever or FakeRetriever(found)
    config = Settings(_env_file=None, env="development", **{**defaults, **settings})
    return SearchPipeline(retriever, ByScore(), llm, config).run(
        FakeDB(category), category, memory, language=language
    )


# --- catalog results ------------------------------------------------------------------


def test_results_follow_the_models_rating():
    llm = FakeLLM(reason=rated((1, 0.3), (2, 0.9)))
    out = search(llm, [candidate(1, "Jaws"), candidate(2, "Titanic")])
    assert [r.title for r in out.results] == ["Titanic", "Jaws"]
    assert out.results[0].reason == "It fits."
    assert sum(out.results[0].breakdown.values()) == pytest.approx(out.results[0].confidence)
    assert not out.degraded


def test_without_the_model_search_order_stays_and_no_rating_is_shown():
    out = search(FakeLLM(), [candidate(1, "Jaws"), candidate(2, "Titanic")])
    assert [r.title for r in out.results] == ["Jaws", "Titanic"]
    assert out.degraded
    assert "llm" not in out.results[0].breakdown
    assert out.results[0].reason is None


def test_nothing_fits_is_less_certain_than_a_weak_match():
    nothing = search(FakeLLM(reason=rated()), [candidate()]).results[0]
    weak = search(FakeLLM(reason=rated((1, 0.05))), [candidate()]).results[0]
    assert nothing.confidence < weak.confidence


def test_a_broken_reply_is_asked_for_once_more():
    llm = FakeLLM(reason=["not json", json.dumps(rated((1, 0.9)))])
    assert search(llm, [candidate()]).results[0].reason == "It fits."
    assert llm.count("reason") == 2


def test_ratings_for_made_up_items_only_are_no_answer():
    out = search(FakeLLM(reason=rated((77, 0.9))), [candidate()])
    assert out.degraded
    assert "llm" not in out.results[0].breakdown


def test_the_wrong_language_is_dropped():
    reply = {"matches": [{"item_id": 1, "reason": "Это он", "rating": 0.9}]}
    assert search(FakeLLM(reason=reply), [candidate()]).results[0].reason is None


def test_the_reranker_decides_the_order():
    found = [candidate(1, "Jaws", rerank=-9), candidate(2, "Titanic", rerank=1)]
    out = search(FakeLLM(), found)
    assert [(r.title, r.ranks.close_reading) for r in out.results] == [("Titanic", 1), ("Jaws", 2)]
    assert (out.catalog_size, out.translation) == (713, None)


# --- titles the model names -------------------------------------------------------------


def test_a_confident_catalog_match_needs_no_second_opinion(stored):
    llm = FakeLLM(reason=rated((1, 1.0)), name=named())
    out = search(llm, [candidate(rerank=5.0)])
    assert [r.title for r in out.results] == ["Titanic"]
    assert stored == []


def test_a_surer_outside_title_goes_first():
    llm = FakeLLM(reason=rated((1, 0.3)), name=named())
    best, other = search(llm, [candidate()]).results
    assert (best.title, best.confidence, best.item_id) == ("Counting Stars", 82.0, 900)
    assert best.breakdown == {"ai_knowledge": 82.0}
    assert best.metadata["source"] == outside.SOURCE
    assert (best.reason, best.confidence_note) == ("The words match.", "Exact lyrics.")
    assert other.title == "Titanic"


def test_a_named_title_goes_below_every_surer_match():
    # In the model's order, but the second one is surer because the reranker agrees.
    found = [candidate(1, "Jaws", rerank=-6), candidate(2, "Titanic", rerank=1)]
    llm = FakeLLM(reason=rated((1, 0.6), (2, 0.55)), name=named(confidence=0.5))
    results = search(llm, found).results
    assert [r.title for r in results] == ["Jaws", "Titanic", "Counting Stars"]


def test_a_named_title_replaces_the_least_certain_of_a_full_list():
    found = [candidate(i, f"Film {i}", rerank=1.0 if i == 5 else -9 + i / 10) for i in range(1, 6)]
    llm = FakeLLM(
        reason=rated((1, 0.6), (2, 0.55), (3, 0.5), (4, 0.45), (5, 0.4)), name=named(confidence=0.5)
    )
    without = search(llm, found, freeform_enabled=False).results
    results = search(llm, found).results
    least = min(without, key=lambda r: r.confidence)
    assert len(results) == 5 and least.confidence < 50
    assert "Counting Stars" in [r.title for r in results]
    assert least.title not in [r.title for r in results]


def test_a_less_sure_outside_title_goes_below():
    llm = FakeLLM(reason=rated((1, 0.8)), name=named(confidence=0.1))
    assert [r.title for r in search(llm, [candidate()]).results] == ["Titanic", "Counting Stars"]


def test_an_outside_title_is_never_certain():
    assert search(FakeLLM(name=named(confidence=1.0))).results[0].confidence == 90.0


def test_agreement_lifts_the_catalog_row_instead_of_repeating_it(stored):
    llm = FakeLLM(reason=rated((1, 0.3), (2, 0.2)), name=named("The Titanic", confidence=0.8))
    out = search(llm, [candidate(1, "Jaws"), candidate(2, "Titanic")])
    assert [r.title for r in out.results] == ["Titanic", "Jaws"]
    assert out.results[0].confidence == 80.0
    assert out.results[0].breakdown["ai_agreement"] > 0
    assert stored == []


def test_the_exact_title_wins_over_a_variant():
    llm = FakeLLM(reason=rated((1, 0.3), (2, 0.2)), name=named("Dune", confidence=0.8))
    out = search(llm, [candidate(1, "Dune: Part Two"), candidate(2, "Dune")])
    assert out.results[0].title == "Dune"


def test_the_exact_title_in_the_catalog_wins_over_a_variant_in_the_results():
    row = Item(id=7, title="The Avengers", description="Loki attacks.", item_metadata={})
    retriever = FakeRetriever([candidate(1, "Avengers: Infinity War")], in_catalog=row)
    llm = FakeLLM(reason=rated((1, 0.3)), name=named("The Avengers", confidence=0.9))
    best, other = search(llm, retriever=retriever).results
    assert (best.item_id, best.confidence) == (7, 90.0)
    assert "ai_agreement" not in other.breakdown


def test_agreement_never_moves_a_result_down():
    found = [candidate(1, "Titanic", rerank=-6), candidate(2, "Jaws", rerank=2)]
    llm = FakeLLM(reason=rated((1, 0.6), (2, 0.55)), name=named("Titanic", confidence=0.5))
    assert search(llm, found).results[0].title == "Titanic"


def test_a_sequel_is_not_the_named_title():
    llm = FakeLLM(reason=rated((1, 0.3)), name=named("Portal 2"))
    out = search(llm, [candidate(1, "Portal")], category="games")
    assert [r.title for r in out.results] == ["Portal 2", "Portal"]


def test_a_named_title_the_search_missed_comes_from_the_catalog(stored):
    row = Item(id=7, title="Counting Stars", description="From the catalog.", item_metadata={})
    out = search(FakeLLM(name=named()), retriever=FakeRetriever(in_catalog=row))
    assert (out.results[0].item_id, out.results[0].description) == (7, "From the catalog.")
    assert stored == []


def test_no_title_named_adds_nothing(stored):
    assert search(FakeLLM(name=named(title=" "))).results == []
    assert stored == []


def test_songs_are_named_by_the_stronger_model():
    llm = FakeLLM(name=named())
    search(llm, category="songs", song_identify_model="strong")
    search(llm, category="movies", song_identify_model="strong")
    assert [model for kind, _, model in llm.calls if kind == "name"] == ["strong", None]


# --- follow-up question and category hint -------------------------------------------------


@pytest.mark.parametrize(
    ("replies", "asked"),
    [
        ({"reason": rated((1, 1.0))}, False),
        ({"reason": rated((1, 0.2))}, True),
        ({"reason": rated((1, 0.2)), "name": named()}, True),
        ({"reason": rated((1, 0.2)), "name": named("Titanic", 0.9)}, False),
    ],
    ids=["sure", "unsure", "outside title", "model agrees with the catalog"],
)
def test_a_question_is_asked_while_the_answer_is_unsettled(replies, asked):
    llm = FakeLLM(question={"question": "Was it animated?"}, **replies)
    out = search(llm, [candidate(rerank=5.0 if not asked else 0.0)])
    assert out.clarifying_question == ("Was it animated?" if asked else None)


def test_a_question_is_asked_when_nothing_was_found():
    out = search(FakeLLM(question={"question": "Was it animated?"}))
    assert out.clarifying_question == "Was it animated?"
    assert not out.degraded


SONGS = {"suspected_category": "songs", "message": "Looks like a song."}


def test_another_category_is_suggested():
    out = search(FakeLLM(reason=rated((1, 0.4), mismatch=SONGS)), [candidate()])
    assert (out.suggestion.suspected_category, out.suggestion.message) == (
        "songs", "Looks like a song.",
    )  # fmt: skip


def test_the_suggestion_survives_ratings_for_made_up_items():
    out = search(FakeLLM(reason=rated((77, 0.4), mismatch=SONGS)), [candidate()])
    assert out.suggestion.suspected_category == "songs"
    assert not out.degraded


@pytest.mark.parametrize(
    ("rating", "suspected"), [(0.95, "songs"), (0.4, "movies"), (0.4, "podcasts")]
)
def test_a_contradicting_or_unknown_category_is_not_suggested(rating, suspected):
    mismatch = {"suspected_category": suspected, "message": ""}
    out = search(FakeLLM(reason=rated((1, rating), mismatch=mismatch)), [candidate()])
    assert out.suggestion is None


# --- what is searched for ---------------------------------------------------------------


def test_a_lyric_is_searched_by_its_guessed_song():
    guess = {"title": "Bohemian Rhapsody", "artist": "Queen", "description": "Operatic rock."}
    llm, retriever = FakeLLM(song=guess), FakeRetriever()
    memory = "is this the real life"
    search(llm, category="songs", memory=memory, retriever=retriever, song_guess_enabled=True)
    assert retriever.searches == [
        (
            f"{memory} Bohemian Rhapsody Queen",
            f"{memory}\nBohemian Rhapsody by Queen. Operatic rock.",
        )
    ]


@pytest.mark.parametrize("song", [None, {"title": ""}])
def test_without_a_song_guess_the_memory_is_searched(song):
    retriever = FakeRetriever()
    search(
        FakeLLM(song=song), category="songs", memory="some lyric",
        retriever=retriever, song_guess_enabled=True,
    )  # fmt: skip
    assert retriever.searches == [("some lyric", "some lyric")]


def test_only_songs_are_guessed():
    llm = FakeLLM()
    search(llm, category="movies", song_guess_enabled=True)
    assert llm.count("song") == 0


def test_azerbaijani_is_searched_in_english_and_answered_from_the_original(monkeypatch):
    explained = []
    monkeypatch.setattr(pipeline, "add_evidence", lambda *args: explained.append(args[2]))
    llm, retriever = FakeLLM(translate="a ship sinks", reason=rated((1, 0.9))), FakeRetriever(
        [candidate()]
    )
    out = search(llm, memory="gəmi batır", retriever=retriever, translate_enabled=True)
    assert retriever.searches == [("a ship sinks", "a ship sinks")]
    assert out.translation == "a ship sinks"
    assert explained == ["a ship sinks"]
    assert "gəmi batır" in next(user for kind, user, _ in llm.calls if kind == "reason")


def test_hyde_only_feeds_the_search_by_meaning():
    retriever = FakeRetriever()
    search(FakeLLM(hyde="A liner hits ice."), retriever=retriever, hyde_enabled=True)
    assert retriever.searches == [("a ship that sinks", "a ship that sinks\nA liner hits ice.")]


# --- cost and speed ---------------------------------------------------------------------


def test_the_three_calls_run_at_the_same_time():
    together = threading.Barrier(3, timeout=5)

    class WaitForTheOthers(FakeLLM):
        def _answer(self, system, user, model=None):
            together.wait()  # raises unless all three calls are in flight
            return super()._answer(system, user, model)

    llm = WaitForTheOthers(
        reason=rated((1, 0.2)), name=named(), question={"question": "Which decade?"}
    )
    assert search(llm, [candidate()]).clarifying_question == "Which decade?"


def test_disabled_calls_are_not_made():
    llm = FakeLLM(reason=rated((1, 0.2)))
    search(llm, [candidate()], freeform_enabled=False, clarify_enabled=False)
    assert [kind for kind, _, _ in llm.calls] == ["reason"]
