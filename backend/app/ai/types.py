"""Shared AI-layer data types. Kept in their own module so retriever and reranker
can both depend on them without importing each other."""

from dataclasses import dataclass, field


def catalog_text(title: str, description: str, metadata: dict) -> str:
    """What the search models read about an item. The artist is included because songs
    are remembered as "the one by ..."."""
    artist = metadata.get("artist")
    name = f"{title}. {artist}" if artist else title
    return f"{name}. {description}".strip()


@dataclass
class Candidate:
    """One retrieved catalog item flowing through the search pipeline.

    `retrieval_score` is the hybrid fusion score; `rerank_score` is filled by the
    cross-encoder. Phase 4 blends these (plus the LLM's rating) into a confidence."""

    item_id: int
    title: str
    description: str
    image_url: str | None = None
    source_url: str | None = None
    metadata: dict = field(default_factory=dict)
    retrieval_score: float = 0.0
    rerank_score: float | None = None
    # Places in the search by meaning, by words and by the reranker, counted from 1.
    meaning_rank: int | None = None
    word_rank: int | None = None
    rerank_rank: int | None = None
