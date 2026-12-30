"""Loose title matching shared by the search pipeline (grey-zone freeform vs grounded
comparison) and the daily challenge (guess checking)."""

import re
import unicodedata


def slug(title: str) -> str:
    """Letters and digits of any script, lowercase and without accents, joined by hyphens.
    Capped so `gpt:<slug>` fits the external_id column. A title made only of symbols
    keeps them, so two such titles stay different."""
    decomposed = unicodedata.normalize("NFKD", title.casefold())
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return (re.sub(r"[\W_]+", "-", plain).strip("-") or plain.strip())[:120]


def same_title(a: str, b: str) -> bool:
    """Loose title equality: slug-normalize and treat one being contained in the other
    as a match (so "Hello" ≈ "Hello from the Other Side", but "We Will Rock You" ≠
    "Don't Stop Believin'")."""
    sa, sb = slug(a), slug(b)
    return sa == sb or sa in sb or sb in sa
