"""Model replies are messy. Whatever is usable must survive, the rest must fail cleanly."""

import json

import pytest

from app.ai.llm_output import (
    Clarification,
    Clues,
    Identification,
    LLMOutputError,
    Reasoning,
    SongGuess,
    parse_reply,
)

REPLY = '{"matches": [{"item_id": 1, "reason": "fits", "rating": 0.9}], "category_mismatch": null}'


@pytest.mark.parametrize("raw", [REPLY, f"```json\n{REPLY}\n```", f"Sure! {REPLY} Bye."])
def test_json_is_found_inside_prose_and_fences(raw):
    assert parse_reply(raw, Reasoning).matches[0].item_id == 1


@pytest.mark.parametrize("raw", ["", "   ", "no json here", "{broken", "} backwards {", "[1, 2]"])
def test_replies_without_json_are_rejected(raw):
    for model in (Reasoning, Identification, SongGuess, Clarification, Clues):
        with pytest.raises(LLMOutputError):
            parse_reply(raw, model)


def _matches(*entries) -> list:
    return parse_reply(json.dumps({"matches": entries}), Reasoning).matches


def test_one_bad_match_does_not_cost_the_others():
    good = {"item_id": 1, "reason": "fits", "rating": 0.9}
    assert [m.item_id for m in _matches({"item_id": 2, "rating": 5}, good, "junk")] == [1]


def test_the_same_item_counts_once():
    matches = _matches({"item_id": 1, "rating": 0.9}, {"item_id": 1, "rating": 0.2})
    assert [(m.item_id, m.rating) for m in matches] == [(1, 0.9)]


def test_only_bad_matches_is_a_bad_reply():
    with pytest.raises(LLMOutputError):
        _matches({"item_id": 1, "rating": 5})


def test_no_matches_is_a_valid_answer():
    assert _matches() == []


def test_text_is_trimmed_and_safe_for_postgres():
    raw = '{"title": " Du\\u0000ne\\ud83d ", "confidence": 0.5, "detail": null}'
    named = parse_reply(raw, Identification)
    assert named.title == "Dune"
    assert named.detail == ""


@pytest.mark.parametrize(
    ("written", "shown"),
    [
        ("In *Inception*, a thief...", "In Inception, a thief..."),
        ("**Dark** and *Alien*", "Dark and Alien"),
        ("M*A*S*H", "M*A*S*H"),
        ("5 * 3 * 2", "5 * 3 * 2"),
    ],
)
def test_emphasis_marks_are_removed_from_text(written, shown):
    assert _matches({"item_id": 1, "reason": written, "rating": 0.9})[0].reason == shown


@pytest.mark.parametrize("mismatch", [{}, "", "songs", False, [], {"message": "x"}, None])
def test_a_malformed_side_remark_does_not_cost_the_matches(mismatch):
    match = {"item_id": 1, "rating": 0.9}
    raw = json.dumps({"matches": [match], "category_mismatch": mismatch})
    reply = parse_reply(raw, Reasoning)
    assert [m.item_id for m in reply.matches] == [1]
    assert reply.category_mismatch is None


def test_null_matches_means_none():
    assert parse_reply('{"matches": null}', Reasoning).matches == []


def test_a_paragraph_is_no_title():
    raw = json.dumps({"title": "x" * 600, "confidence": 0.9})
    assert parse_reply(raw, Identification).title == ""


def test_an_unsure_song_guess_is_valid():
    assert parse_reply('{"title": "", "artist": ""}', SongGuess).title == ""
    assert parse_reply('{"title": "Imagine"}', SongGuess).artist == ""


def test_clues_are_required():
    assert parse_reply('{"clues": ["a", 2]}', Clues).clues == ["a", "2"]
    with pytest.raises(LLMOutputError):
        parse_reply('{"noclues": 1}', Clues)
