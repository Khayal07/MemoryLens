"""Which language a memory is in, and which language the answer has to be in."""

import pytest

from app.ai.language import is_wrong_language, needs_translation
from app.ai.prompts import clarify, identify, reasoning
from app.ai.prompts.language import language_directive
from app.infra.cache import _key
from app.schemas.search import SearchRequest


@pytest.mark.parametrize(
    "memory",
    [
        "qəribə bir film haqqında",
        "hakker haqqinda bir film",
        "gemi batir ve ask",
        "it sahibini gozleyir",  # "it" is a dog
        "he, hemin film",
        "qadin oxuyur i will always love you",
        "The Rock kimi kecel bir aktyor",
    ],
)
def test_azerbaijani_is_translated_with_or_without_diacritics(memory):
    assert needs_translation(memory)


def test_english_is_not_translated():
    assert not needs_translation("a hacker finds out the world is fake")


@pytest.mark.parametrize(
    ("text", "memory", "language"),
    [
        ("Это фильм", "a jury in a room", "az"),
        ("Это фильм", "hakker haqqında film", None),
        ("é uma série sobre um professor", "a jury in a room", "en"),
        ("é uma série sobre um professor", "a chemistry teacher", None),
        ("Bu həmin filmdir", "qəribə xatirə", "en"),
    ],
)
def test_text_in_the_wrong_language(text, memory, language):
    assert is_wrong_language(text, memory, language)


@pytest.mark.parametrize(
    ("text", "memory", "language"),
    [
        ("Bu, məhz həmin filmdir", "a jury in a room", "az"),
        ("Bu, kimyagər haqqında serialdır", "kimyaçı müəllim", None),
        ("Это фильм о хакере", "фильм о хакере", None),
        ("A courtroom drama", "qəribə xatirə", "en"),
        # Valid English that isn't plain ASCII.
        ("The hero of Pokémon — Ash — “catches” them", "a boy and his monsters", "en"),
    ],
)
def test_text_in_the_right_language(text, memory, language):
    assert not is_wrong_language(text, memory, language)


def test_prompts_name_the_chosen_language():
    assert "Azerbaijani" in reasoning.build_user_prompt("Movies", ["movies"], "m", [], "az")
    assert "Azerbaijani" in identify.build_user_prompt("Movies", "m", "az")
    assert "Azerbaijani" in clarify.build_user_prompt("Movies", "m", [], "az")
    assert "English" in language_directive("en")
    assert language_directive(None) == ""


def test_each_language_has_its_own_cache_entry():
    keys = {_key("movies", "twelve jurors", language) for language in ("en", "az", None)}
    assert len(keys) == 3


def test_language_is_optional_in_a_search():
    assert SearchRequest(category="movies", query="a memory", language="az").language == "az"
    assert SearchRequest(category="movies", query="a memory").language is None
