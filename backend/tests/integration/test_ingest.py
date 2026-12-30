from sqlalchemy import select

from app.infra.models import Category, Item, ItemEmbedding
from app.ingest import runner


class FakeEmbedder:
    def __init__(self, value: float) -> None:
        self.value = value

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[self.value] * 384 for _ in texts]


def test_embed_again_reaches_every_searchable_item(db, monkeypatch):
    songs = db.execute(select(Category.id).where(Category.key == "songs")).scalar_one()
    db.add(Item(category_id=songs, external_id="gpt:x", title="From outside", description=""))
    db.commit()
    monkeypatch.setattr(runner, "get_embedder", lambda: FakeEmbedder(0.5))
    loaded = sum(runner.ingest_category(key, source="fixture") for key in ("songs", "games"))

    monkeypatch.setattr(runner, "get_embedder", lambda: FakeEmbedder(0.25))
    assert runner.embed_again() == loaded
    vectors = db.execute(select(ItemEmbedding.embedding)).scalars().all()
    assert len(vectors) == loaded  # titles from outside stay unsearchable
    assert {float(vector[0]) for vector in vectors} == {0.25}
