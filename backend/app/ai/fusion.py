"""Reciprocal Rank Fusion — merges several ranked lists into one without needing
the underlying scores to be comparable. This is why we can blend pgvector cosine
distance (vector) and ts_rank (keyword) cleanly: only positions matter.

score(item) = Σ over lists weight / (k + rank), rank counted from 1. Larger k softens the
weight of top positions; 60 is the canonical default. The weights let one
leg (the search by meaning) count for more than another."""


def reciprocal_rank_fusion(
    ranked_lists: list[list[int]], weights: list[float], k: int = 60
) -> list[tuple[int, float]]:
    """Fuse ranked id lists. Returns (item_id, score) pairs, highest score first."""
    scores: dict[int, float] = {}
    for ranked, weight in zip(ranked_lists, weights, strict=True):
        for rank, item_id in enumerate(ranked, 1):
            scores[item_id] = scores.get(item_id, 0.0) + weight / (k + rank)
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
