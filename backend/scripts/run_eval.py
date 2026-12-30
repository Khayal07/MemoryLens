"""Benchmark: recall@k and MRR. eval/dataset.json and eval/tuning.json are for choosing
between variants, eval/heldout.json only confirms the choice.

    python -m scripts.run_eval                               # hybrid + rerank, no LLM, free
    python -m scripts.run_eval --dataset heldout
    python -m scripts.run_eval --no-rerank --label no-rerank
    python -m scripts.run_eval --leg vector --label vector-only
    python -m scripts.run_eval --hyde --label hyde           # +1 LLM call per query
    python -m scripts.run_eval --song-guess --label songs    # +1 LLM call per song query
    python -m scripts.run_eval --full --label full           # what the user sees, paid

A hit needs the exact title (or a listed alias) after slug normalization. `--full` also
reports grounded recall@1: the share of queries whose top result is the right catalog row
rather than an answer from the model's own knowledge.

The run stops if an expected title is missing from the catalog, because recall would then
measure the seed data. Each run saves metrics, settings, catalog size and per-case ranks
to eval/results/.
"""

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from app.ai.matching import slug
from app.ai.pipeline import RETRIEVED
from scripts.fetch_models import MODELS

EVAL_DIR = Path(__file__).resolve().parent.parent / "eval"
RESULTS_DIR = EVAL_DIR / "results"
SETTINGS_ECHO = (
    "openai_model", "song_identify_model", "rrf_vector_weight", "rrf_keyword_weight",
    "rerank_top_n", "hyde_enabled", "translate_enabled", "freeform_enabled",
    "freeform_confidence_floor", "freeform_grey_margin", "song_guess_enabled",
)  # fmt: skip
# USD per million tokens (input, output), OpenAI list prices.
PRICES = {"gpt-6-luna": (0.10, 0.50), "gpt-4o-mini": (0.15, 0.60)}


def find_rank(expected: list[str], titles: list[str]) -> int | None:
    """1-based rank of the first result matching any expected title, else None."""
    wanted = {slug(title) for title in expected}
    return next((pos for pos, title in enumerate(titles, 1) if slug(title) in wanted), None)


def recall_at_k(ranks: list[int | None], k: int) -> float:
    if not ranks:
        return 0.0
    return sum(1 for r in ranks if r is not None and r <= k) / len(ranks)


def mean_reciprocal_rank(ranks: list[int | None]) -> float:
    """Average of 1/rank (a miss contributes 0)."""
    if not ranks:
        return 0.0
    return sum(1.0 / r for r in ranks if r is not None) / len(ranks)


def grounded_at_1(cases: list[dict]) -> float:
    if not cases:
        return 0.0
    return sum(1 for c in cases if c["rank"] == 1 and c["grounded"]) / len(cases)


def missing_titles(cases: list[dict], catalog: dict[str, list[str]]) -> list[str]:
    """Expected titles that have no catalog row. `catalog` maps category to title slugs."""
    return [
        f"{c['id']} {c['expected'][0]}"
        for c in cases
        if not any(slug(e) in catalog.get(c["category"], []) for e in c["expected"])
    ]


def _retrieve(pipeline, db, category, query: str, args) -> list[str]:
    if args.leg == "hybrid" and args.rerank:
        candidates = pipeline.find_candidates(db, category, query)
    else:
        keywords, meaning = pipeline.expand(category, query)
        if args.leg == "hybrid":
            candidates = pipeline.retriever.search(
                db, category.id, keywords, k=RETRIEVED, embed_text=meaning
            )
        else:
            candidates = pipeline.retriever.search_leg(
                db, category.id, keywords, args.leg, meaning
            )
        if args.rerank:
            candidates = pipeline.reranker.rerank(query, candidates)
    return [c.title for c in candidates[: args.k]]


def _run_case(pipeline, categories: dict, case: dict, args) -> dict:
    from app.infra.db import SessionLocal

    started = time.time()
    grounded = True
    with SessionLocal() as db:
        if args.full:
            response = pipeline.run(db, case["category"], case["query"], max_results=args.k)
            titles = [r.title for r in response.results]
            if response.results:
                grounded = response.results[0].metadata.get("source") != "gpt-knowledge"
        else:
            titles = _retrieve(pipeline, db, categories[case["category"]], case["query"], args)
        db.rollback()  # drop free-form rows the pipeline flushed
    return {
        "id": case["id"],
        "category": case["category"],
        "difficulty": case["difficulty"],
        "lang": case.get("lang", "en"),
        "expected": case["expected"][0],
        "rank": find_rank(case["expected"], titles),
        "grounded": grounded,
        "top": titles,
        "seconds": round(time.time() - started, 2),
    }


def _load_catalog() -> tuple[dict, dict[str, list[str]]]:
    """Categories by key, and the title slugs of every searchable item per category."""
    from sqlalchemy import select

    from app.infra.db import SessionLocal
    from app.infra.models import Category, Item, ItemEmbedding

    with SessionLocal() as db:
        categories = {c.key: c for c in db.execute(select(Category)).scalars()}
        rows = db.execute(
            select(Category.key, Item.title)
            .join(Item, Item.category_id == Category.id)
            .join(ItemEmbedding, ItemEmbedding.item_id == Item.id)
        ).all()
    titles: dict[str, list[str]] = {}
    for key, title in rows:
        titles.setdefault(key, []).append(slug(title))
    return categories, titles


def _llm_usage() -> dict:
    """Tokens and list-price cost of every LLM call made by this process."""
    from app.core.metrics import LLM_TOKENS

    tokens: dict[str, dict[str, int]] = {}
    for sample in next(iter(LLM_TOKENS.collect())).samples:
        if sample.name.endswith("_total"):
            model = tokens.setdefault(sample.labels["model"], {})
            model[sample.labels["kind"]] = int(sample.value)
    cost = sum(
        (used.get("input", 0) * PRICES[model][0] + used.get("output", 0) * PRICES[model][1]) / 1e6
        for model, used in tokens.items()
        if model in PRICES
    )
    unpriced = sorted(set(tokens) - set(PRICES))
    return {"tokens": tokens, "usd": round(cost, 4), "models_without_price": unpriced}


def _metrics(cases: list[dict], k: int) -> dict:
    ranks = [c["rank"] for c in cases]
    return {
        "recall@1": round(recall_at_k(ranks, 1), 3),
        "recall@3": round(recall_at_k(ranks, 3), 3),
        f"recall@{k}": round(recall_at_k(ranks, k), 3),
        "mrr": round(mean_reciprocal_rank(ranks), 3),
        "grounded@1": round(grounded_at_1(cases), 3),
        "n": len(cases),
    }


def _group(cases: list[dict], field: str, k: int) -> dict:
    names = sorted({c[field] for c in cases})
    return {name: _metrics([c for c in cases if c[field] == name], k) for name in names}


def run(args) -> dict:
    from app.ai.pipeline import get_pipeline

    path = EVAL_DIR / f"{args.dataset}.json"
    cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    if args.category:
        cases = [c for c in cases if c["category"] == args.category]
    categories, catalog = _load_catalog()
    if missing := missing_titles(cases, catalog):
        sys.exit(f"{len(missing)} expected titles are not in the catalog: {missing}")

    pipeline = get_pipeline()
    settings = pipeline.settings
    if not args.full:  # only the model calls asked for
        off = {"translate_enabled": False, "song_guess_enabled": args.song_guess}
        settings = settings.model_copy(update=off)
    if args.hyde:
        settings = settings.model_copy(update={"hyde_enabled": True})
    settings = settings.model_copy(update={"rerank_top_n": max(args.k, settings.rerank_top_n)})
    pipeline.settings = settings
    started = time.time()
    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(lambda c: _run_case(pipeline, categories, c, args), cases))

    # Per category and difficulty, English only: a few Azerbaijani cases would skew them.
    english = [c for c in results if c["lang"] == "en"]
    return {
        "label": args.label,
        "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
        "config": {
            "dataset": args.dataset,
            "mode": "full-pipeline" if args.full else "retrieval",
            "leg": args.leg,
            "rerank": args.rerank,
            # Retrieval mode never translates, so its Azerbaijani scores show the
            # English-only models on their own.
            "translate": settings.translate_enabled,
            "hyde": settings.hyde_enabled,
            "song_guess": settings.song_guess_enabled,
            "k": args.k,
            "catalog": {key: len(titles) for key, titles in sorted(catalog.items())},
            "settings": {name: getattr(settings, name) for name in SETTINGS_ECHO},
            "models": {name: f"{m['repo']}@{m['revision'][:7]}" for name, m in MODELS.items()},
        },
        "metrics": _metrics(results, args.k),
        "by_language": _group(results, "lang", args.k),
        "by_category": _group(english, "category", args.k),
        "by_difficulty": _group(english, "difficulty", args.k),
        "llm": _llm_usage(),
        "seconds": round(time.time() - started, 1),
        "cases": results,
    }


def _print_summary(summary: dict) -> None:
    print(f"\n=== {summary['label']} on {summary['config']['dataset']} ({summary['seconds']}s, "
          f"${summary['llm']['usd']}) ===")  # fmt: skip
    if summary["llm"]["models_without_price"]:
        print(f"  cost excludes {summary['llm']['models_without_price']}: no price listed")
    print("  " + "  ".join(f"{name} {value}" for name, value in summary["metrics"].items()))
    for section in ("by_language", "by_category", "by_difficulty"):
        for name, group in summary[section].items():
            print(f"  {name:<8} r@1 {group['recall@1']:.3f}  mrr {group['mrr']:.3f}  "
                  f"grounded@1 {group['grounded@1']:.3f}  n={group['n']}")  # fmt: skip
    for case in summary["cases"]:
        if case["rank"] != 1:
            print(f"  {case['id']} rank={case['rank']} want={case['expected']!r} "
                  f"got={case['top'][:3]}")  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=["dataset", "tuning", "heldout"], default="dataset")
    parser.add_argument("--label", default="baseline", help="name for the results file")
    parser.add_argument("--k", type=int, default=5, help="results scored per query")
    parser.add_argument("--leg", choices=["hybrid", "vector", "keyword"], default="hybrid")
    parser.add_argument("--no-rerank", dest="rerank", action="store_false")
    parser.add_argument("--hyde", action="store_true")
    parser.add_argument("--song-guess", dest="song_guess", action="store_true")
    parser.add_argument("--full", action="store_true", help="run the whole pipeline (paid)")
    parser.add_argument("--category", help="only run one category's cases")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()

    summary = run(args)
    _print_summary(summary)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    out = RESULTS_DIR / f"{stamp}_{args.dataset}_{args.label}.json"
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nSaved {out.relative_to(EVAL_DIR.parent)}")


if __name__ == "__main__":
    main()
