"""How sure a result is, from 0 to 100, as the sum of separate signals:

- llm: the model's rating of the match
- rerank: the cross-encoder's score for (memory, catalog text)
- retrieval: the fused search rank, relative to the best candidate

The parts are shown to the user, so they always add up to the total. If the model didn't
answer, the other two are scaled up instead of assuming a rating nobody gave."""

import math

WEIGHTS = {"llm": 50.0, "rerank": 35.0, "retrieval": 15.0}


def score(
    rating: float | None, rerank_score: float, retrieval_score: float, best_retrieval: float
) -> dict[str, float]:
    signals = {
        "rerank": 1.0 / (1.0 + math.exp(-rerank_score)),
        "retrieval": retrieval_score / best_retrieval if best_retrieval > 0 else 0.0,
    }
    if rating is not None:
        signals = {"llm": rating, **signals}
    scale = 100.0 / sum(WEIGHTS[name] for name in signals)
    return {name: round(WEIGHTS[name] * value * scale, 1) for name, value in signals.items()}


def total(breakdown: dict[str, float]) -> float:
    return round(min(100.0, max(0.0, sum(breakdown.values()))), 1)
