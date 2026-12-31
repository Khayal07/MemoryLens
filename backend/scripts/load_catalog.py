"""Copy the catalog from the local database into a hosted one, for example Neon.

    docker compose exec api python -m scripts.load_catalog

Asks for the address of the other database and never shows it. Creates or updates the tables
there, then copies every catalog entry with its vector. Accounts and searches stay here.
Running it again writes only what has changed, and it never deletes anything."""

import os
import warnings
from collections import Counter
from getpass import GetPassWarning, getpass
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Text, cast, func, literal_column, make_url, or_, pool, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.infra.db import make_engine
from app.infra.models import Category, Item, ItemEmbedding

BACKEND = Path(__file__).resolve().parent.parent
FREE_STORAGE_MB = 1000  # Neon's free plan, December 2026
ROWS_AT_ONCE = 250
ITEMS, VECTORS, CATEGORIES = Item.__table__, ItemEmbedding.__table__, Category.__table__
COPIED = ("title", "description", "metadata", "image_url", "source_url")


class Stop(Exception):
    """Something the user has to know. The text must not contain the address."""


def direct(address: str):
    """Neon shows the address of its connection pooler first. Changing tables needs the
    direct one, which is the same without "-pooler"."""
    url = make_url(address.strip())
    if url.host and url.host.endswith(".neon.tech"):
        url = url.set(host=url.host.replace("-pooler.", ".", 1))
    return url


def read_catalog(source: Connection) -> list[dict]:
    rows = source.execute(
        select(
            CATEGORIES.c.key.label("category"),
            ITEMS.c.external_id,
            *(ITEMS.c[name] for name in COPIED),
            VECTORS.c.embedding,
            cast(VECTORS.c.search_tsv, Text).label("search_tsv"),
        )
        .join_from(ITEMS, CATEGORIES)
        .join(VECTORS, VECTORS.c.item_id == ITEMS.c.id)
        .order_by(ITEMS.c.id)
    )
    return [dict(row) for row in rows.mappings()]


def write_catalog(target: Connection, rows: list[dict]) -> Counter:
    """Returns how many entries are new, changed and the same."""
    category_ids = dict(target.execute(select(CATEGORIES.c.key, CATEGORIES.c.id)).all())
    written = Counter()
    for part in _parts(rows):
        entries = [
            {
                "category_id": category_ids[row["category"]],
                "external_id": row["external_id"],
                **{name: row[name] for name in COPIED},
            }
            for row in part
        ]
        written += _upsert(target, ITEMS, entries, ["category_id", "external_id"], COPIED)

    item_ids = {
        (category_id, external_id): item_id
        for item_id, category_id, external_id in target.execute(
            select(ITEMS.c.id, ITEMS.c.category_id, ITEMS.c.external_id)
        )
    }
    for part in _parts(rows):
        vectors = [
            {
                "item_id": item_ids[category_ids[row["category"]], row["external_id"]],
                "embedding": row["embedding"],
                "search_tsv": cast(row["search_tsv"], VECTORS.c.search_tsv.type),
            }
            for row in part
        ]
        _upsert(target, VECTORS, vectors, ["item_id"], ("embedding", "search_tsv"))
    written["same"] = len(rows) - written["new"] - written["changed"]
    return written


def _upsert(target: Connection, table, values: list[dict], keys, columns) -> Counter:
    statement = insert(table).values(values)
    fresh = {name: statement.excluded[name] for name in columns}
    statement = statement.on_conflict_do_update(
        index_elements=keys,
        set_=fresh,
        where=or_(*(table.c[name].is_distinct_from(value) for name, value in fresh.items())),
    ).returning(literal_column("xmax = 0"))  # true for a new row
    return Counter("new" if new else "changed" for new in target.execute(statement).scalars())


def _parts(rows: list[dict]):
    return (rows[start : start + ROWS_AT_ONCE] for start in range(0, len(rows), ROWS_AT_ONCE))


def upgrade_tables(target: Connection) -> None:
    config = Config(BACKEND / "alembic.ini")
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    config.attributes["connection"] = target
    command.upgrade(config, "head")


def _megabytes(connection: Connection, size) -> float:
    return connection.execute(select(size)).scalar_one() / 1_000_000


def _local_catalog(address) -> tuple[list[dict], float]:
    """The entries and how many megabytes they take."""
    try:
        with make_engine(address, poolclass=pool.NullPool).connect() as source:
            tables = ("items", "item_embeddings")
            size = sum(_megabytes(source, func.pg_total_relation_size(name)) for name in tables)
            return read_catalog(source), size
    except OperationalError:
        raise Stop("The local database doesn't answer. Is docker compose running?") from None


def load(address: str) -> None:
    here = make_url(get_settings().database_url)
    there = direct(address)
    if (here.host, here.port, here.database) == (there.host, there.port, there.database):
        raise Stop("This is the local database itself.")

    rows, needed = _local_catalog(here)
    if not rows:
        raise Stop("The local catalog is empty. Load it first, see docs/CATALOG.md.")
    print(f"Local catalog: {len(rows)} entries, {needed:.0f} MB.")

    engine = make_engine(there, poolclass=pool.NullPool)
    used = func.pg_database_size(func.current_database())
    with engine.connect() as target:
        before = _megabytes(target, used)
    if before + needed > FREE_STORAGE_MB:
        raise Stop(f"It would not fit: {before:.0f} MB of {FREE_STORAGE_MB} MB are used already.")
    print("Connected. Updating the tables.")
    with engine.begin() as target:
        upgrade_tables(target)
    print("Copying. This can take a minute.")
    with engine.begin() as target:  # all or nothing
        written = write_catalog(target, rows)
    with engine.connect() as target:
        after = _megabytes(target, used)
    print(f"Done: {written['new']} new, {written['changed']} changed, {written['same']} the same.")
    print(f"The database uses {after:.0f} MB. Neon's free plan has {FREE_STORAGE_MB} MB.")


def main() -> None:
    warnings.simplefilter("error", GetPassWarning)  # stop if the input can't be hidden
    try:
        address = os.environ.get("TARGET_DATABASE_URL") or getpass(
            "Paste the connection string of the other database (it stays hidden): "
        )
        load(address)
    except Stop as reason:
        raise SystemExit(f"Stopped. {reason}") from None
    except Exception as exc:
        # The text of an error can contain the address, so only its kind is shown.
        cause = getattr(exc, "orig", None) or exc
        code = getattr(cause, "sqlstate", None)
        raise SystemExit(
            f"Stopped, no entry was copied ({type(cause).__name__}{f', {code}' if code else ''}). "
            "Check the connection string and your internet connection, then run it again."
        ) from None


if __name__ == "__main__":
    main()
