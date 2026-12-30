"""The daily challenge under concurrent requests."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from app.services import challenge_service


class CountingLLM:
    calls = 0

    def complete_json(self, *_args, **_kwargs):
        CountingLLM.calls += 1
        return '{"clues": ["first", "second", "third"]}'


@pytest.fixture(autouse=True)
def fake_llm(monkeypatch, add_item):
    CountingLLM.calls = 0
    monkeypatch.setattr("app.ai.llm.LLMClient", CountingLLM)
    add_item("The Blair Witch Project", "tmdb:7")


def test_first_visitors_share_one_challenge_and_one_model_call(client, sign_up):
    auth = sign_up("alice@example.com")
    with ThreadPoolExecutor(6) as pool:
        replies = list(
            pool.map(lambda _: client.get("/api/v1/challenge/today", headers=auth), range(6))
        )
    assert [r.status_code for r in replies] == [200] * 6
    assert len({r.json()["number"] for r in replies}) == 1
    assert CountingLLM.calls == 1


def test_parallel_guesses_cannot_pass_the_limit(client, sign_up):
    auth = sign_up("alice@example.com")
    number = client.get("/api/v1/challenge/today", headers=auth).json()["number"]
    with ThreadPoolExecutor(8) as pool:
        codes = list(
            pool.map(
                lambda n: client.post(
                    "/api/v1/challenge/guess",
                    json={"number": number, "guess": f"wrong {n}"},
                    headers=auth,
                ).status_code,
                range(8),
            )
        )
    assert codes.count(200) == challenge_service.GUESS_LIMIT
    assert codes.count(409) == 8 - challenge_service.GUESS_LIMIT
    assert client.get("/api/v1/challenge/today", headers=auth).json()["guesses_used"] == 3


def test_a_guess_for_another_day_costs_nothing(client, sign_up):
    auth = sign_up("alice@example.com")
    number = client.get("/api/v1/challenge/today", headers=auth).json()["number"]
    reply = client.post(
        "/api/v1/challenge/guess", json={"number": number + 1, "guess": "x"}, headers=auth
    )
    assert reply.status_code == 409
    assert client.get("/api/v1/challenge/today", headers=auth).json()["guesses_used"] == 0
