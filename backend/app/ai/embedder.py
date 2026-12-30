"""Local sentence-transformers embedder. Free, runs in-process, no per-call cost.
The model is loaded lazily and cached so startup stays cheap and tests that don't
embed don't pay the import cost."""

from functools import lru_cache
from threading import Lock

from app.core.config import get_settings
from app.infra.models import EMBEDDING_DIM

# bge models recommend this instruction prefix on the *query* side only.
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "
BATCH_SIZE = 32


class SentenceTransformerEmbedder:
    dim = EMBEDDING_DIM

    def __init__(self, model_name: str) -> None:
        # Imported here so importing this module is cheap (torch is heavy).
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)
        # The tokenizer is not thread-safe and searches run in a thread pool.
        self._lock = Lock()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for start in range(0, len(texts), BATCH_SIZE):
            # One batch per lock, so ingesting a catalog doesn't hold up searches.
            with self._lock:
                vectors.extend(
                    self._model.encode(
                        texts[start : start + BATCH_SIZE],
                        normalize_embeddings=True,
                        convert_to_numpy=True,
                    )
                )
        return [v.tolist() for v in vectors]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_texts([QUERY_INSTRUCTION + text])[0]


@lru_cache
def get_embedder() -> SentenceTransformerEmbedder:
    return SentenceTransformerEmbedder(get_settings().embedding_model)
