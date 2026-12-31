"""HTTP tests against a real Postgres. They need TEST_DATABASE_URL, which must name a
database whose name ends in "_test", because every test starts by emptying it."""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")


def pytest_collection_modifyitems(items):
    if TEST_DATABASE_URL:
        return
    skip = pytest.mark.skip(reason="TEST_DATABASE_URL is not set")
    for item in items:
        if "integration" in item.path.parts:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def _schema():
    from alembic import command
    from alembic.config import Config

    name = TEST_DATABASE_URL.rsplit("/", 1)[-1].split("?")[0]
    assert name.endswith("_test"), "refusing to empty a database that isn't a test database"
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
def db(_schema):
    from app.infra.db import SessionLocal

    with SessionLocal() as session:
        session.execute(text("truncate users, items restart identity cascade"))
        session.execute(text("truncate searches, rate_limits restart identity cascade"))
        session.commit()
        yield session


@pytest.fixture
def client(db, no_redis):
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def sign_up(client):
    def make(email: str) -> dict:
        resp = client.post(
            "/api/v1/auth/register", json={"email": email, "password": "long-enough-1"}
        )
        assert resp.status_code == 201, resp.text
        return {"Authorization": f"Bearer {resp.json()['access_token']}"}

    return make


@pytest.fixture
def add_item(db):
    from sqlalchemy import select

    from app.infra.models import Category, Item

    def make(title: str, external_id: str, category: str = "movies") -> int:
        category_id = db.execute(
            select(Category.id).where(Category.key == category)
        ).scalar_one()
        item = Item(
            category_id=category_id,
            external_id=external_id,
            title=title,
            description=f"About {title}.",
            item_metadata={},
            image_url="https://img.example/x.jpg",
        )
        db.add(item)
        db.commit()
        return item.id

    return make


@pytest.fixture
def add_search(db):
    from sqlalchemy import select

    from app.infra.models import Category, Search, SearchResult

    def make(user_id: int, query: str, item_id: int, confidence: float = 80.0) -> int:
        category_id = db.execute(
            select(Category.id).where(Category.key == "movies")
        ).scalar_one()
        snapshot = {"query": query, "category": "movies", "results": []}
        search = Search(
            user_id=user_id, category_id=category_id, raw_query=query, response_json=snapshot
        )
        search.results.append(SearchResult(item_id=item_id, confidence=confidence, rank=0))
        db.add(search)
        db.commit()
        return search.id

    return make
