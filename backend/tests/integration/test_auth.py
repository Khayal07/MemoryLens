"""Sessions and login limits."""

from app.core import rate_limit
from app.core.security import create_access_token, create_refresh_token

PASSWORD = "long-enough-1"


def _login(client, email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_wrong_password_and_unknown_email_look_the_same(client, sign_up):
    sign_up("alice@example.com")
    wrong = _login(client, "alice@example.com", "nope-nope-nope")
    unknown = _login(client, "nobody@example.com", "nope-nope-nope")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_guessing_is_limited_without_locking_the_owner_out(client, sign_up, monkeypatch):
    sign_up("alice@example.com")
    codes = [_login(client, "alice@example.com", f"guess-{n}").status_code for n in range(21)]
    assert codes == [401] * 20 + [429]
    monkeypatch.setattr("app.api.v1.auth.client_ip", lambda _request: "the owner's address")
    assert _login(client, "alice@example.com", PASSWORD).status_code == 200


def test_guessing_from_many_addresses_is_limited_too(client, sign_up):
    sign_up("alice@example.com")
    for _ in range(100):  # as if they came from 100 addresses
        rate_limit.hit("rl:login:alice@example.com", limit=100, window_seconds=900)
    assert _login(client, "Alice@example.com", PASSWORD).status_code == 429


def test_page_loads_do_not_use_up_the_login_limit(client, sign_up):
    auth = sign_up("alice@example.com")
    assert {client.get("/api/v1/auth/me", headers=auth).status_code for _ in range(40)} == {200}


def test_refresh_needs_a_refresh_token_of_an_existing_user(client, sign_up):
    sign_up("alice@example.com")

    def refresh(token):
        return client.post("/api/v1/auth/refresh", json={"refresh_token": token}).status_code

    assert refresh(create_refresh_token(1)) == 200
    assert refresh(create_access_token(1)) == 401
    assert refresh(create_refresh_token(999)) == 401
    assert refresh("garbage") == 401


def test_a_refresh_token_does_not_open_the_api(client, sign_up):
    sign_up("alice@example.com")
    auth = {"Authorization": f"Bearer {create_refresh_token(1)}"}
    assert client.get("/api/v1/auth/me", headers=auth).status_code == 401
