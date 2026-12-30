"""The search pipeline: translate → retrieve → rerank → ask the model → rank answers.

Retrieval and reranking run locally and only return catalog items. The model then does
three things at once: rates and explains those items, names a title from its own
knowledge, and writes a follow-up question. If it is unavailable, the search still
answers from the catalog and marks the response as degraded."""

from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import structlog
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import confidence, outside
from app.ai.cleaning import clean_query
from app.ai.evidence import add_evidence
from app.ai.language import is_wrong_language, needs_translation
from app.ai.llm import LLMClient, LLMError
from app.ai.llm_output import (
    Clarification,
    Identification,
    LLMOutputError,
    Reasoning,
    SongGuess,
    parse_reply,
)
from app.ai.matching import same_title, slug
from app.ai.prompts import clarify, hyde, identify, reasoning, song_guess, translate
from app.ai.reranker import CrossEncoderReranker
from app.ai.retriever import HybridRetriever
from app.ai.types import Candidate
from app.core.config import Settings, get_settings
from app.domain.categories import CATEGORY_KEYS
from app.infra.models import Category
from app.schemas.search import MismatchSuggestion, Ranks, ResultItem, SearchResponse

log = structlog.get_logger()

RETRIEVED = 30
# An answer from the model's own knowledge is never shown as more certain than this.
MAX_OUTSIDE_CONFIDENCE = 90.0
# A rating this high contradicts "this is about another category".
STRONG_RATING = 0.85
_REPAIR_HINT = "\n\nIMPORTANT: respond with ONLY valid JSON of the required shape."


class SearchPipeline:
    def __init__(self, retriever, reranker, llm, settings: Settings) -> None:
        self.retriever = retriever
        self.reranker = reranker
        self.llm = llm
        self.settings = settings

    def run(
        self,
        db: Session,
        category_key: str,
        query: str,
        max_results: int = 5,
        language: str | None = None,
    ) -> SearchResponse:
        memory = clean_query(query)
        category = db.execute(select(Category).where(Category.key == category_key)).scalar_one()
        # Model calls take seconds. Ending the transaction hands the connection back to
        # the pool meanwhile, otherwise a few slow searches would use up all of them.
        db.commit()
        english = self._to_english(memory)
        candidates = self.find_candidates(db, category, english)
        db.commit()

        reasoned, named, question = self._ask_model(category, memory, candidates, language)
        results = self._grounded_results(memory, candidates, reasoned, language)[:max_results]
        results = self._add_named(db, category, memory, results, named, language)
        if len(results) > max_results:  # the named title came on top
            results.remove(min(results[1:], key=lambda r: r.confidence))
        from_catalog = [r for r in results if r.metadata.get("source") != outside.SOURCE]
        add_evidence(db, self.retriever.embedder, english, from_catalog)
        return SearchResponse(
            query=query,
            category=category_key,
            results=results,
            suggestion=self._other_category(category_key, memory, reasoned, language),
            clarifying_question=question if self._is_unsettled(results) else None,
            degraded=bool(candidates) and reasoned is None,
            translation=english if english != memory else None,
            catalog_size=self.retriever.count(db, category.id),
        )

    # --- local search ---------------------------------------------------------------

    def find_candidates(self, db: Session, category: Category, english: str) -> list[Candidate]:
        """The catalog items that fit best, best first."""
        keywords, meaning = self.expand(category, english)
        found = self.retriever.search(
            db, category.id, keywords, k=RETRIEVED, embed_text=meaning
        )
        reranked = self.reranker.rerank(english, found)
        for place, candidate in enumerate(reranked, 1):
            candidate.rerank_rank = place
        return reranked[: self.settings.rerank_top_n]

    def _to_english(self, memory: str) -> str:
        """The local models only know English. The model still sees the original memory."""
        if not self.settings.translate_enabled or not needs_translation(memory):
            return memory
        return self._text(translate.SYSTEM_PROMPT, memory) or memory

    def expand(self, category: Category, memory: str) -> tuple[str, str]:
        """Texts for the keyword search and for the search by meaning."""
        if category.key == "songs" and self.settings.song_guess_enabled:
            # The catalog has no lyrics, so a quoted line finds nothing on its own.
            guess = self._json(
                SongGuess,
                song_guess.SYSTEM_PROMPT,
                song_guess.build_user_prompt(memory),
                model=self.settings.song_identify_model,
            )
            if guess and guess.title:
                return (
                    f"{memory} {guess.title} {guess.artist}",
                    f"{memory}\n{guess.title} by {guess.artist}. {guess.description}",
                )
        if self.settings.hyde_enabled:
            imagined = self._text(
                hyde.SYSTEM_PROMPT.format(category=category.display_name),
                hyde.build_user_prompt(category.display_name, memory),
            )
            if imagined:
                return memory, f"{memory}\n{imagined}"
        return memory, memory

    # --- model calls ----------------------------------------------------------------

    def _ask_model(self, category, memory: str, candidates: list[Candidate], language):
        """Three independent calls, run together because they are most of the wait. They
        don't touch the database."""
        with ThreadPoolExecutor(max_workers=3) as pool:
            reasoned = pool.submit(self._reason, category, memory, candidates, language)
            named = pool.submit(self._name_title, category, memory, language)
            question = pool.submit(self._write_question, category, memory, candidates, language)
            return reasoned.result(), named.result(), question.result()

    def _reason(self, category, memory, candidates, language) -> Reasoning | None:
        if not candidates:
            return None
        prompt = reasoning.build_user_prompt(
            category.display_name, sorted(CATEGORY_KEYS), memory, candidates, language
        )
        reply = self._json(Reasoning, reasoning.SYSTEM_PROMPT, prompt, attempts=2)
        if reply and reply.matches:
            known = {c.item_id for c in candidates}
            reply.matches = [m for m in reply.matches if m.item_id in known]
            if not reply.matches and not reply.category_mismatch:
                log.warning("pipeline.bad_reply", expected="Reasoning", error="only unknown ids")
                return None
        return reply

    def _name_title(self, category, memory, language) -> Identification | None:
        if not self.settings.freeform_enabled:
            return None
        return self._json(
            Identification,
            identify.SYSTEM_PROMPT.format(category=category.display_name),
            identify.build_user_prompt(category.display_name, memory, language),
            model=self.settings.song_identify_model if category.key == "songs" else "",
        )

    def _write_question(self, category, memory, candidates, language) -> str | None:
        if not self.settings.clarify_enabled:
            return None
        reply = self._json(
            Clarification,
            clarify.SYSTEM_PROMPT.format(category=category.display_name),
            clarify.build_user_prompt(
                category.display_name, memory, [c.title for c in candidates[:5]], language
            ),
        )
        return _in_language(reply.question, memory, language) if reply else None

    def _json[M: BaseModel](
        self, reply_type: type[M], system: str, user: str, model: str = "", attempts: int = 1
    ) -> M | None:
        for attempt in range(attempts):
            try:
                raw = self.llm.complete_json(
                    system, user + _REPAIR_HINT * attempt, model=model or None
                )
                return parse_reply(raw, reply_type)
            except LLMOutputError as exc:
                log.warning("pipeline.bad_reply", expected=reply_type.__name__, error=str(exc))
            except LLMError as exc:
                log.warning("pipeline.llm_failed", wanted=reply_type.__name__, error=str(exc))
                return None
        return None

    def _text(self, system: str, user: str) -> str:
        try:
            return self.llm.complete_text(system, user).strip()
        except LLMError as exc:
            log.warning("pipeline.llm_failed", wanted="text", error=str(exc))
            return ""

    # --- answers --------------------------------------------------------------------

    def _grounded_results(
        self, memory: str, candidates: list[Candidate], reasoned: Reasoning | None, language
    ) -> list[ResultItem]:
        """Candidates in the model's order, or in search order if it didn't answer or
        found that nothing fits."""
        best = max((c.retrieval_score for c in candidates), default=0.0)

        def result(candidate: Candidate, rating: float | None, reason: str) -> ResultItem:
            breakdown = confidence.score(
                rating, candidate.rerank_score, candidate.retrieval_score, best
            )
            return ResultItem(
                item_id=candidate.item_id,
                title=candidate.title,
                description=candidate.description,
                image_url=candidate.image_url,
                source_url=candidate.source_url,
                metadata=candidate.metadata,
                confidence=confidence.total(breakdown),
                reason=_in_language(reason, memory, language),
                breakdown=breakdown,
                ranks=Ranks(
                    meaning=candidate.meaning_rank,
                    words=candidate.word_rank,
                    close_reading=candidate.rerank_rank,
                ),
            )

        if reasoned and reasoned.matches:
            by_id = {c.item_id: c for c in candidates}
            matches = sorted(reasoned.matches, key=lambda m: m.rating, reverse=True)
            return [result(by_id[m.item_id], m.rating, m.reason) for m in matches]
        return [result(c, None if reasoned is None else 0.0, "") for c in candidates]

    def _add_named(
        self, db: Session, category, memory: str, results: list[ResultItem], named, language
    ) -> list[ResultItem]:
        """Bring in the title the model named from its own knowledge, unless the catalog
        already has a confident answer."""
        settings = self.settings
        sure_enough = settings.freeform_confidence_floor + settings.freeform_grey_margin
        if not named or not named.title or any(r.confidence >= sure_enough for r in results):
            return results
        named_confidence = min(named.confidence * 100, MAX_OUTSIDE_CONFIDENCE)
        note = _in_language(named.confidence_reason, memory, language)
        reason = _in_language(named.reason, memory, language)

        # The exact title first, in the results or elsewhere in the catalog. Only then a
        # variant, or "The Avengers" would count as "Avengers: Infinity War".
        agreed = next((r for r in results if slug(r.title) == slug(named.title)), None)
        item = None if agreed else self.retriever.find_by_title(db, category.id, named.title)
        if not agreed and not item:
            agreed = next((r for r in results if same_title(r.title, named.title)), None)
        if agreed:
            # Search and the model found it independently, which makes it more likely.
            place = results.index(agreed)
            results = [r for r in results if r is not agreed]
            lift = round(named_confidence - agreed.confidence, 1)
            if lift > 0:
                agreed.breakdown = {**agreed.breakdown, "ai_agreement": lift}
                agreed.confidence = confidence.total(agreed.breakdown)
            agreed.reason = agreed.reason or reason
            agreed.confidence_note = note
            place = min(place, _place_for(agreed, results))
            return [*results[:place], agreed, *results[place:]]

        # In the catalog but missed by the search, or not in the catalog at all.
        in_catalog = item is not None
        item = item or outside.get_or_create(db, category, named)
        breakdown = {"ai_knowledge": round(named_confidence, 1)}
        result = ResultItem(
            item_id=item.id,
            title=item.title,
            description=(None if in_catalog else named.description) or item.description or "",
            image_url=item.image_url,
            source_url=item.source_url,
            metadata=item.item_metadata,
            confidence=confidence.total(breakdown),
            reason=reason,
            breakdown=breakdown,
            confidence_note=note,
        )
        place = _place_for(result, results)
        return [*results[:place], result, *results[place:]]

    def _is_unsettled(self, results: list[ResultItem]) -> bool:
        """Whether one more detail from the user would help."""
        if not results:
            return True
        best = results[0]
        return (
            best.metadata.get("source") == outside.SOURCE
            or best.confidence < self.settings.clarify_floor
        )

    @staticmethod
    def _other_category(
        category_key: str, memory: str, reasoned: Reasoning | None, language
    ) -> MismatchSuggestion | None:
        if not reasoned or not reasoned.category_mismatch:
            return None
        if any(m.rating >= STRONG_RATING for m in reasoned.matches):
            return None
        suspected = reasoned.category_mismatch.suspected_category
        if suspected not in CATEGORY_KEYS or suspected == category_key:
            return None
        message = _in_language(reasoned.category_mismatch.message, memory, language)
        return MismatchSuggestion(suspected_category=suspected, message=message or "")


def _in_language(text: str, memory: str, language: str | None) -> str | None:
    """Text the user can read, or None if it is empty or in the wrong language."""
    return None if not text or is_wrong_language(text, memory, language) else text


def _place_for(result: ResultItem, results: list[ResultItem]) -> int:
    """Below everything at least as certain. The results are in the model's order, which
    isn't always the order of their confidence."""
    surer = [i for i, r in enumerate(results) if r.confidence >= result.confidence]
    return surer[-1] + 1 if surer else 0


@lru_cache
def get_pipeline() -> SearchPipeline:
    """The shared pipeline. The local models load on first use."""
    settings = get_settings()
    reranker = CrossEncoderReranker(settings.reranker_model)
    return SearchPipeline(HybridRetriever(), reranker, LLMClient(), settings)
