"""Title comparison, for answers the model names and guesses in the daily challenge."""

import re
import unicodedata

_ARTICLES = {"the", "a", "an"}
_FILLER = _ARTICLES | {"of", "and", "in", "on", "to", "for", "with"}


def slug(title: str) -> str:
    """Letters and digits of any script, lowercase and without accents, joined by hyphens.
    Capped so `gpt:<slug>` fits the external_id column. A title made only of symbols
    keeps them, so two such titles stay different."""
    decomposed = unicodedata.normalize("NFKD", title.casefold())
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return (re.sub(r"[\W_]+", "-", plain).strip("-") or plain.strip())[:120]


def _words(title: str) -> list[str]:
    words = slug(title).split("-")
    return words[1:] if len(words) > 1 and words[0] in _ARTICLES else words


def _main_title(title: str) -> str:
    """The part before a subtitle: "Dune: Part Two" and "Dune (2021)" give "Dune"."""
    return re.split(r": | - | \(", title, maxsplit=1)[0]


def same_title(a: str, b: str) -> bool:
    """Equal apart from case, accents, punctuation and a leading article, or one is the
    other without its subtitle. "Portal" and "Portal 2" are different titles."""
    words_a, words_b = _words(a), _words(b)
    return (
        words_a == words_b
        or words_a == _words(_main_title(b))
        or _words(_main_title(a)) == words_b
    )


def is_correct_guess(guess: str, title: str) -> bool:
    """Players may leave words out ("blair witch"), but have to name most of the title."""
    if same_title(guess, title):
        return True
    guessed = set(_words(guess)) - _FILLER
    wanted = set(_words(title)) - _FILLER
    return bool(guessed) and guessed <= wanted and len(guessed) >= 0.6 * len(wanted)
