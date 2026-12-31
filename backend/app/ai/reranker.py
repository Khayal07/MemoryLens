"""Cross-encoder reranker. Unlike the embedder, which reads query and document separately, a
cross-encoder reads (query, candidate) together. That gives much sharper relevance, but it's
expensive, so it only sees what the search found. Local model: free and deterministic."""

from threading import Lock

from app.ai.local_model import LocalModel
from app.ai.types import Candidate, catalog_text


class CrossEncoderReranker:
    def __init__(self) -> None:
        self._model = LocalModel("reranker")
        # Searches run in a thread pool. Reranking two at once would finish neither earlier.
        self._lock = Lock()

    def rerank(self, query: str, candidates: list[Candidate]) -> list[Candidate]:
        """All candidates, best first."""
        with self._lock:
            for c in candidates:
                text = catalog_text(c.title, c.description, c.metadata)
                c.rerank_score = float(self._model.run(query, text)[0])
        return sorted(candidates, key=lambda c: c.rerank_score, reverse=True)
