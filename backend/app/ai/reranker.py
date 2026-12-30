"""Cross-encoder reranker. Unlike the bi-encoder embedder (which scores query and
document independently), a cross-encoder reads (query, candidate) together, giving
much sharper relevance — but it's expensive, so we only run it on the fused top-N.
Local model → free and deterministic."""

from functools import lru_cache
from threading import Lock

from app.ai.types import Candidate, catalog_text
from app.core.config import get_settings


class CrossEncoderReranker:
    def __init__(self, model_name: str) -> None:
        from sentence_transformers import CrossEncoder

        self._model = CrossEncoder(model_name)
        # The tokenizer is not thread-safe and searches run in a thread pool.
        self._lock = Lock()

    def rerank(self, query: str, candidates: list[Candidate]) -> list[Candidate]:
        """All candidates, best first."""
        if not candidates:
            return []
        pairs = [(query, catalog_text(c.title, c.description, c.metadata)) for c in candidates]
        with self._lock:
            scores = self._model.predict(pairs)
        for candidate, score in zip(candidates, scores, strict=True):
            candidate.rerank_score = float(score)
        return sorted(candidates, key=lambda c: c.rerank_score, reverse=True)


@lru_cache
def get_reranker() -> CrossEncoderReranker:
    return CrossEncoderReranker(get_settings().reranker_model)
