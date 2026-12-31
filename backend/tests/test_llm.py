"""The LLM client: provider order, broken answers, and token counting."""

import httpx
import pytest

from app.ai.llm import LLMClient, LLMError, _Provider
from app.core.metrics import LLM_TOKENS

OPENAI = _Provider("openai", "key-1", "small", "https://openai.example")
BACKUP = _Provider("openrouter", "key-2", "free", "https://openrouter.example")


def _answer(content="hello", **extra) -> dict:
    return {"choices": [{"message": {"content": content}}], **extra}


@pytest.fixture
def respond(monkeypatch):
    """Answer each request with the next reply, and record what was sent."""
    sent = []

    def use(*replies):
        queue = list(replies)

        def post(self, url, json, headers):
            sent.append({"url": url, **json})
            reply = queue.pop(0)
            if isinstance(reply, Exception):
                raise reply
            if isinstance(reply, httpx.Response):
                reply.request = httpx.Request("POST", url)
                return reply
            return httpx.Response(200, json=reply, request=httpx.Request("POST", url))

        monkeypatch.setattr(httpx.Client, "post", post)
        return sent

    return use


@pytest.mark.parametrize(
    "broken",
    [
        httpx.ConnectError("down"),
        httpx.Response(401, json={"error": "bad key"}),
        httpx.Response(200, text="<html>not json</html>"),
        {"choices": []},
        {"choices": None},
        _answer(None),
        _answer("  "),
        ["not", "an", "object"],
    ],
    ids=["offline", "refused", "not json", "no choices", "null choices", "null", "blank", "list"],
)
def test_the_backup_answers_when_the_first_provider_fails(respond, broken):
    sent = respond(broken, _answer("from the backup"))
    assert LLMClient([OPENAI, BACKUP]).complete_text("s", "u") == "from the backup"
    assert [s["url"].split("/")[2] for s in sent] == ["openai.example", "openrouter.example"]


def test_an_error_when_every_provider_fails(respond):
    respond(httpx.ConnectError("down"), httpx.ConnectError("down"))
    with pytest.raises(LLMError):
        LLMClient([OPENAI, BACKUP]).complete_text("s", "u")
    with pytest.raises(LLMError, match="No LLM provider"):
        LLMClient([]).complete_text("s", "u")


def test_another_model_is_only_asked_for_at_openai(respond):
    sent = respond(httpx.ConnectError("down"), _answer("{}"))
    LLMClient([OPENAI, BACKUP]).complete_json("s", "u", model="strong")
    assert [s["model"] for s in sent] == ["strong", "free"]


def test_every_call_has_a_ceiling_in_the_providers_terms(respond):
    sent = respond(httpx.ConnectError("down"), _answer("{}"))
    LLMClient([OPENAI, BACKUP]).complete_json("s", "u")
    openai, backup = sent
    assert (openai["max_completion_tokens"], openai.get("max_tokens")) == (2000, None)
    assert (backup["max_tokens"], backup.get("max_completion_tokens")) == (2000, None)
    assert openai["response_format"] == backup["response_format"] == {"type": "json_object"}


@pytest.mark.parametrize(
    ("model", "effort"), [("gpt-6-luna", "none"), ("gpt-4o-mini", None), ("gpt-4.1-mini", None)]
)
def test_models_that_can_think_first_are_told_not_to(respond, model, effort):
    sent = respond(_answer("{}"), _answer("{}"))
    LLMClient([OPENAI]).complete_json("s", "u", model=model)
    assert sent[0].get("reasoning_effort") == effort
    LLMClient([BACKUP]).complete_json("s", "u", model=model)
    assert "reasoning_effort" not in sent[1]


@pytest.mark.parametrize(
    ("usage", "expected"),
    [({"prompt_tokens": 7, "completion_tokens": 3}, (7, 3)), (None, (0, 0)), ({}, (0, 0))],
)
def test_tokens_are_counted_also_when_the_provider_omits_them(respond, usage, expected):
    def counted():
        labels = [LLM_TOKENS.labels("small", kind) for kind in ("input", "output")]
        return [label._value.get() for label in labels]

    before = counted()
    respond(_answer(usage=usage))
    LLMClient([OPENAI]).complete_text("s", "u")
    assert tuple(a - b for a, b in zip(counted(), before, strict=True)) == expected


def test_a_provider_that_hangs_is_not_waited_for_again(respond):
    sent = respond(httpx.ReadTimeout("slow"), _answer("one"), _answer("two"))
    client = LLMClient([OPENAI, BACKUP])
    assert [client.complete_text("s", "u") for _ in range(2)] == ["one", "two"]
    assert [s["url"].split("/")[2] for s in sent] == [
        "openai.example",
        "openrouter.example",
        "openrouter.example",
    ]


def test_if_all_hang_the_next_call_fails_at_once(respond):
    sent = respond(httpx.ReadTimeout("slow"), httpx.ConnectTimeout("slow"))
    client = LLMClient([OPENAI, BACKUP])
    for _ in range(3):
        with pytest.raises(LLMError):
            client.complete_text("s", "u")
    assert len(sent) == 2
