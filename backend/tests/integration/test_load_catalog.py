"""Copying the catalog into another database. Here both are the same test database: the
catalog is read first, then changed, then written back."""

import pytest
from sqlalchemy import func, select, text

from app.infra.db import engine
from app.infra.models import Item, ItemEmbedding, User
from app.ingest import runner
from scripts import load_catalog


@pytest.fixture
def catalog(db, monkeypatch):
    class FakeEmbedder:
        def embed_texts(self, texts):
            return [[0.5] * 384 for _ in texts]

    monkeypatch.setattr(runner, "get_embedder", FakeEmbedder)
    for category in ("songs", "games"):
        runner.ingest_category(category, source="fixture")
    return _read()


def _read() -> list[dict]:
    with engine.connect() as source:
        rows = load_catalog.read_catalog(source)
    return [row | {"embedding": list(row["embedding"])} for row in rows]


def _write(rows) -> dict:
    with engine.begin() as target:
        return load_catalog.write_catalog(target, rows)


def test_copies_everything_once(db, catalog):
    db.execute(text("truncate items restart identity cascade"))
    db.commit()
    assert _write(catalog) == {"new": len(catalog), "changed": 0, "same": 0}
    assert _write(catalog) == {"new": 0, "changed": 0, "same": len(catalog)}
    assert _read() == catalog


def test_updates_changes_and_leaves_the_rest_alone(db, catalog):
    db.add(User(email="someone@example.com", password_hash="x"))
    song = db.scalars(select(Item).order_by(Item.id)).first()
    title, song.title = song.title, "Changed"
    db.add(Item(category_id=song.category_id, external_id="only:here", title="Extra"))
    db.commit()
    other_vector = [{**catalog[1], "embedding": [0.25] * 384}]

    assert _write([catalog[0], *other_vector, *catalog[2:]]) == {
        "new": 0,
        "changed": 2,
        "same": len(catalog) - 2,
    }
    db.expire_all()
    assert song.title == title
    assert db.scalar(select(func.count(Item.id))) == len(catalog) + 1
    assert db.scalar(select(func.count(ItemEmbedding.item_id))) == len(catalog)
    assert db.scalar(select(func.count(User.id))) == 1
