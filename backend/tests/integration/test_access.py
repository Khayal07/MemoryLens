"""One user must never read or change what belongs to another."""

from app.infra.models import Search
from app.services.catalog_admin import catalog_stats


def _user_id(client, auth) -> int:
    return client.get("/api/v1/auth/me", headers=auth).json()["id"]


def test_private_routes_need_a_token(client):
    for method, path in [
        ("get", "/searches"),
        ("get", "/searches/1"),
        ("get", "/collections"),
        ("get", "/analytics"),
        ("get", "/constellation"),
        ("get", "/challenge/today"),
        ("post", "/search"),
        ("post", "/feedback"),
        ("post", "/challenge/guess"),
        ("post", "/searches/1/share"),
    ]:
        assert client.request(method, f"/api/v1{path}", json={}).status_code == 401, path


def test_collections_are_private(client, sign_up, add_item):
    alice, bob = sign_up("alice@example.com"), sign_up("bob@example.com")
    item = add_item("Dune", "tmdb:1")
    made = client.post("/api/v1/collections", json={"name": "Mine"}, headers=alice).json()
    path = f"/api/v1/collections/{made['id']}"

    assert client.get("/api/v1/collections", headers=bob).json() == []
    assert client.patch(path, json={"name": "Stolen"}, headers=bob).status_code == 404
    assert client.post(f"{path}/items", json={"item_id": item}, headers=bob).status_code == 404
    assert client.delete(path, headers=bob).status_code == 404
    assert client.get("/api/v1/collections", headers=alice).json()[0]["name"] == "Mine"


def test_a_collection_name_is_taken_once(client, sign_up):
    alice, bob = sign_up("alice@example.com"), sign_up("bob@example.com")

    def create(name, user):
        return client.post("/api/v1/collections", json={"name": name}, headers=user)

    first, second = create(" Mine ", alice).json(), create("Other", alice).json()
    assert first["name"] == "Mine"
    assert create("Mine", alice).status_code == 409
    assert create("Mine", bob).status_code == 201

    def rename(collection, name):
        path = f"/api/v1/collections/{collection['id']}"
        return client.patch(path, json={"name": name}, headers=alice).status_code

    assert rename(first, "Mine") == 200
    assert rename(second, "Mine") == 409


def test_a_saved_item_has_everything_a_card_shows(client, sign_up, add_item):
    alice = sign_up("alice@example.com")
    item = add_item("Dune", "tmdb:1")
    made = client.post("/api/v1/collections", json={"name": "Mine"}, headers=alice).json()
    path = f"/api/v1/collections/{made['id']}/items"
    assert client.post(path, json={"item_id": item}, headers=alice).status_code == 204
    [saved] = client.get("/api/v1/collections", headers=alice).json()[0]["items"]
    assert saved == {
        "item_id": item,
        "title": "Dune",
        "description": "About Dune.",
        "image_url": "https://img.example/x.jpg",
        "source_url": None,
        "category": "movies",
        "metadata": {},
    }


def test_history_shows_the_best_match(client, sign_up, add_item, add_search, db):
    alice = sign_up("alice@example.com")
    item = add_item("Dune", "tmdb:1")
    search_id = add_search(1, "sand and worms", item)
    [row] = client.get("/api/v1/searches", headers=alice).json()
    assert (row["query"], row["result_count"], row["top_title"]) == ("sand and worms", 1, None)

    def top(snapshot):
        db.get(Search, search_id).response_json = snapshot
        db.commit()
        [row] = client.get("/api/v1/searches", headers=alice).json()
        return row["top_title"], row["top_image"], row["top_confidence"]

    best = {"title": "Dune", "image_url": "x.jpg", "confidence": 80.0}
    assert top({"results": [best, {"title": "Other"}]}) == ("Dune", "x.jpg", 80.0)
    # Searches from before snapshots were kept, and ones that found nothing.
    assert top({}) == top({"results": []}) == top(None) == (None, None, None)
    assert client.get(f"/api/v1/searches/{search_id}", headers=alice).status_code == 404


def test_catalog_stats_count_each_category(db, add_item):
    add_item("Dune", "tmdb:1")
    add_item("Counting Stars", "gpt:counting-stars")
    stats = catalog_stats(db)
    assert stats["total_items"] == 2
    movies = next(c for c in stats["categories"] if c["key"] == "movies")
    assert movies == {
        "key": "movies",
        "display_name": "Movies",
        "items": 2,
        "with_embedding": 0,
        "with_image": 2,
        "gpt_rows": 1,
    }
    assert [c["items"] for c in stats["categories"] if c["key"] != "movies"] == [0] * 5


def test_history_usage_and_sharing_are_private(client, sign_up, add_item, add_search):
    alice, bob = sign_up("alice@example.com"), sign_up("bob@example.com")
    search_id = add_search(_user_id(client, alice), "my secret memory", add_item("Dune", "tmdb:1"))

    assert client.get("/api/v1/searches", headers=bob).json() == []
    usage = client.get("/api/v1/analytics", headers=bob).json()
    assert usage["total_searches"] == 0 and usage["top_queries"] == []
    assert client.post(f"/api/v1/searches/{search_id}/share", headers=bob).status_code == 404
    assert client.get(f"/api/v1/searches/{search_id}", headers=bob).status_code == 404

    mine = client.get("/api/v1/analytics", headers=alice).json()
    assert mine["top_queries"] == [{"label": "my secret memory", "count": 1}]


def test_share_link_is_public_only_after_the_owner_shares(client, sign_up, add_item, add_search):
    alice = sign_up("alice@example.com")
    search_id = add_search(_user_id(client, alice), "shared memory", add_item("Dune", "tmdb:1"))
    token = client.post(f"/api/v1/searches/{search_id}/share", headers=alice).json()["token"]
    assert client.get(f"/api/v1/share/{token}").json()["query"] == "shared memory"
    assert client.get(f"/api/v1/share/{'x' * 22}").status_code == 404


def test_answers_from_someone_elses_search_cannot_be_saved(
    client, sign_up, add_item, add_search
):
    alice, bob = sign_up("alice@example.com"), sign_up("bob@example.com")
    item = add_item("Obscure Film", "gpt:obscure-film")
    search_id = add_search(_user_id(client, alice), "obscure", item)

    def save(auth) -> int:
        made = client.post("/api/v1/collections", json={"name": "List"}, headers=auth).json()
        path = f"/api/v1/collections/{made['id']}/items"
        return client.post(path, json={"item_id": item}, headers=auth).status_code

    assert save(bob) == 404
    assert save(alice) == 204
    client.post(f"/api/v1/searches/{search_id}/share", headers=alice)
    assert save(sign_up("carol@example.com")) == 204


def test_usage_counts_only_catalog_answers_as_grounded(client, sign_up, add_item, add_search):
    alice = sign_up("alice@example.com")
    user_id = _user_id(client, alice)
    add_search(user_id, "one", add_item("Dune", "tmdb:1"), confidence=90)
    add_search(user_id, "two", add_item("Obscure", "gpt:obscure"), confidence=70)
    usage = client.get("/api/v1/analytics", headers=alice).json()
    assert usage["grounded_searches"] == 1
    assert usage["freeform_only_searches"] == 1
    assert usage["avg_confidence"] == 80.0
