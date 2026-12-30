"""Rough language checks for the two languages the app speaks, English and Azerbaijani."""

import re

_CYRILLIC = re.compile(r"[\u0400-\u04FF]")
_NON_ASCII_LETTER = re.compile(r"[^\W\d_a-zA-Z]")
_WORD = re.compile(r"[a-z]+")
# Frequent English words that aren't also Azerbaijani words typed without diacritics
# ("is" is iş, "her" is hər, "on" is ten, "it" is a dog, "he" is hə, "as" is hang).
_ENGLISH = frozenset(
    "the a of and with who his she they that this from by for about where when to but was "
    "are has gets into their while after what which its him them were have you".split()
)
# A memory can mix both: "qadin oxuyur i will always love you".
_AZERBAIJANI = frozenset(
    "bir iki ve ile kimi olan amma sonra hansi deyil haqqinda qadin oglan".split()
)


def looks_english(text: str) -> bool:
    words = set(_WORD.findall(text.lower()))
    return bool(words & _ENGLISH) and not words & _AZERBAIJANI


def is_english_text(text: str) -> bool:
    """For whole paragraphs, where a stray English word proves nothing."""
    words = _WORD.findall(text.lower())
    return bool(words) and sum(w in _ENGLISH for w in words) > 0.12 * len(words)


def needs_translation(memory: str) -> bool:
    """The local models only know English. Azerbaijani is often typed without its special
    letters, so plain ASCII alone doesn't make a memory English."""
    return bool(_NON_ASCII_LETTER.search(memory)) or not looks_english(memory)


def is_wrong_language(text: str, memory: str, language: str | None) -> bool:
    """The small model sometimes slips into Russian or Portuguese. Such text is dropped.

    `language` is the one the user picked, or None to answer in the memory's language."""
    if _CYRILLIC.search(text):
        return not _CYRILLIC.search(memory)
    wants_english = language == "en" or (language is None and looks_english(memory))
    return wants_english and bool(_NON_ASCII_LETTER.search(text)) and not looks_english(text)
