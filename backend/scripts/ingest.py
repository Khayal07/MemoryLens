"""CLI to seed the catalog.

    python -m scripts.ingest --all
    python -m scripts.ingest --category movies --source live --limit 200
    python -m scripts.ingest --category songs            # fixtures
    python -m scripts.ingest --category books --refresh  # same items, current text
"""

import argparse

from app.domain.categories import CATEGORY_KEYS
from app.ingest.runner import REFRESHABLE, ingest_category, refresh_category


def main() -> None:
    parser = argparse.ArgumentParser(description="Misremember catalog ingestion")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--category", choices=sorted(CATEGORY_KEYS))
    group.add_argument("--all", action="store_true", help="ingest every category")
    parser.add_argument("--source", choices=["auto", "fixture", "live"], default="auto")
    parser.add_argument("--limit", type=int, default=1000)
    parser.add_argument(
        "--refresh",
        action="store_true",
        help=f"update the items already stored ({', '.join(REFRESHABLE)})",
    )
    args = parser.parse_args()

    everything = REFRESHABLE if args.refresh else sorted(CATEGORY_KEYS)
    targets = everything if args.all else [args.category]
    if args.refresh and args.category not in (None, *REFRESHABLE):
        parser.error(f"{args.category} can't be refreshed")
    total = 0
    for key in targets:
        if args.refresh:
            count = refresh_category(key)
        else:
            count = ingest_category(key, source=args.source, limit=args.limit)
        print(f"  {key:8} → {count} items")
        total += count
    print(f"Done. {total} items ingested.")


if __name__ == "__main__":
    main()
