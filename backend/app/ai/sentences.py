"""Sentence splitting, good enough for catalog descriptions."""

import re

# After . ! or ? (and a closing quote), but not after initials and common titles.
_END = re.compile(
    r"(?<!\b[A-Z]\.)(?<!\b(?:Mr|Dr|Ms|St|Jr|vs|No)\.)(?<!\bMrs\.)"
    r"(?:(?<=[.!?])|(?<=[.!?][\"'”’)]))\s+(?=[\"'“‘(]?[A-Z0-9ƏÖÜÇŞĞİ])"
)


def split_sentences(text: str) -> list[str]:
    return [part for part in _END.split(" ".join(text.split())) if part]


def shorten(text: str, max_chars: int) -> str:
    """The first sentences that fit, or a cut at a word if not even one does."""
    kept = ""
    for sentence in split_sentences(text):
        if len(kept) + len(sentence) + 1 > max_chars:
            break
        kept = f"{kept} {sentence}".strip()
    return kept or f"{text[:max_chars].rsplit(' ', 1)[0]}…"
