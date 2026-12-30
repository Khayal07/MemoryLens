"""Record the answers the landing page shows to visitors, who can't search yet.

    docker compose exec -T api python -m scripts.save_examples en > frontend/src/examples/en.json

Makes a few cheap model calls per memory. Prints one answer per category as JSON."""

import json
import sys

import structlog

from app.ai.pipeline import get_pipeline
from app.infra.db import SessionLocal

MEMORIES = {
    "en": {
        "movies": "a little clownfish gets taken by a diver, "
        "his nervous dad crosses the ocean to get him back",
        "tv": "a chemistry teacher finds out he has cancer "
        "and starts cooking drugs with a former student",
        "songs": "all my troubles seemed so far away",
        "books": "a spider saves a pig from being slaughtered "
        "by writing words about him in the barn",
        "games": "a 1940s detective questions suspects "
        "and you have to read their faces to see if they lie",
        "actors": "famously kind actor who plays neo and a hitman whose dog gets killed",
    },
    "az": {
        "movies": "balaca balığı dalğıc aparır, qorxaq atası onu tapmaq üçün okeanı keçir",
        "tv": "xərçəng olduğunu öyrənən kimya müəllimi keçmiş şagirdi ilə narkotik bişirir",
        "songs": "bütün dərdlərim çox uzaq görünürdü, mahnı dünən haqqındadır",
        "books": "hörümçək donuzu xilas etmək üçün toruna sözlər yazır",
        "games": "1940-cı illərdə detektiv şübhəlilərin üzünə baxıb yalan danışdıqlarını anlayır",
        "actors": "Matrisdə Neo olan mehriban aktyor, bir filmdə də iti öldürülən qatili oynayır",
    },
}
# What the page shows. Ids are left out because they differ between databases.
SHOWN = {"title", "image_url", "source_url", "metadata", "reason", "evidence", "ranks"}


def main(language: str) -> None:
    examples = {}
    with SessionLocal() as db:
        for category, memory in MEMORIES[language].items():
            answer = get_pipeline().run(db, category, memory, language=language)
            if answer.degraded:
                sys.exit(f"The model did not answer for {category}. Nothing saved.")
            examples[category] = {
                "query": memory,
                "category": category,
                "results": [r.model_dump(include=SHOWN) for r in answer.results],
                "degraded": False,
                "translation": answer.translation,
                "catalog_size": answer.catalog_size,
            }
            print(category, "->", answer.results[0].title, file=sys.stderr)
    print(json.dumps(examples, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    structlog.configure(logger_factory=structlog.PrintLoggerFactory(sys.stderr))
    main(sys.argv[1])
