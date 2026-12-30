"""Odd input gets a 4xx answer. It never reaches the database or leaks internals."""

import json

import pytest

BIG = 2**31


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", f"/items/{BIG}/similar", None),
        ("get", "/items/0/similar", None),
        ("delete", f"/collections/{BIG}", None),
        ("post", f"/searches/{BIG}/share", None),
        ("get", f"/searches/{BIG}", None),
        ("post", "/feedback", {"item_id": BIG, "vote": 1}),
        ("post", "/feedback", {"item_id": 1, "vote": 5}),
        ("post", "/collections", {"name": "nul\x00byte"}),
        ("post", "/collections", {"name": "   "}),
        ("post", "/challenge/guess", {"number": 1, "guess": "\ud800"}),
        ("post", "/search", {"category": "movies", "query": "nul \x00 byte"}),
        ("post", "/search", {"category": "movies", "query": "a film", "language": "xx"}),
        ("get", "/share/%00", None),
    ],
)
def test_bad_input_is_rejected(client, sign_up, method, path, body):
    auth = sign_up("alice@example.com")
    # Encoded here because the test client refuses to send a lone surrogate.
    content = json.dumps(body) if body else None
    resp = client.request(method, f"/api/v1{path}", content=content, headers=auth)
    assert resp.status_code == 422
    assert set(resp.json()) == {"error"}


def test_sql_in_a_guess_or_name_is_just_text(client, sign_up):
    auth = sign_up("alice@example.com")
    name = "'; drop table users; --"
    assert client.post("/api/v1/collections", json={"name": name}, headers=auth).status_code == 201
    assert client.get("/api/v1/collections", headers=auth).json()[0]["name"] == name


def test_validation_errors_do_not_echo_the_password(client):
    body = {"email": "not-an-email", "password": "my-secret-password"}
    resp = client.post("/api/v1/auth/register", json=body)
    assert resp.status_code == 422
    assert "my-secret-password" not in resp.text


def test_large_bodies_are_refused(client):
    assert client.post("/api/v1/auth/login", content=b"x" * 70_000).status_code == 413


def test_large_bodies_are_refused_without_a_declared_size(client):
    chunks = (b"x" * 10_000 for _ in range(100))
    resp = client.post("/api/v1/auth/login", content=chunks)
    assert resp.status_code == 413
    assert resp.json()["error"]["message"] == "Request is too large."
