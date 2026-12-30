"""Turns texts into vectors with the local bge model: free, and no call to another service.
The model is loaded on first use, so the app starts fast and most tests don't need it."""

from functools import lru_cache

from app.ai.local_model import LocalModel

# bge models recommend this instruction prefix on the *query* side only.
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


class Embedder:
    def __init__(self) -> None:
        self._model = LocalModel("embedder")

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(QUERY_INSTRUCTION + text)

    def _embed(self, text: str) -> list[float]:
        # bge reads the meaning of a text from its first token.
        vector = self._model.run(text)[0]
        return (vector / (vector @ vector) ** 0.5).tolist()


@lru_cache
def get_embedder() -> Embedder:
    return Embedder()
