"""Why a result was found: for each part of the memory, the catalog sentence closest to it.

This is the search itself at a smaller scale, not an explanation written afterwards. The
model that searched the catalog compares the parts with the sentences, and words count as
shared when the keyword search would match them."""

import re

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.ports import Embedder
from app.ai.sentences import split_sentences
from app.schemas.search import Evidence, ResultItem, SharedWord

MAX_PARTS = 4
MIN_CHARS = 12  # characters, because Azerbaijani says more with fewer words
_BREAK = re.compile(
    r"[,;.!?]+\s+|\s+(?=(?:while|but|because|until|then|where|when|who|və|amma|sonra|çünki)\b)"
    r"|\s+(?=and (?:he|she|they|it|his|her|their|the|a|an|one)\b)"
)
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?")


def split_memory(memory: str) -> list[str]:
    """The separate things someone remembers, in their own words."""
    parts = [part.strip(" ,;.!?") for part in _BREAK.split(memory)]
    parts = [part for part in parts if part] or [memory]

    def too_short_or_many() -> int | None:
        sizes = [len(part) for part in parts]
        smallest = sizes.index(min(sizes))
        return smallest if sizes[smallest] < MIN_CHARS or len(parts) > MAX_PARTS else None

    while len(parts) > 1 and (i := too_short_or_many()) is not None:
        i = max(1, i)  # join with the part before, or the first two
        parts[i - 1 : i + 1] = [f"{parts[i - 1]}, {parts[i]}"]
    return parts


def add_evidence(
    db: Session, embedder: Embedder, memory: str, english: str, results: list[ResultItem]
) -> None:
    """Fill `evidence` of each result. `english` is what was searched for; the parts are
    shown in the user's own words if the translation splits the same way."""
    parts = split_memory(english)
    own_words = split_memory(memory)
    said = own_words if len(own_words) == len(parts) else parts
    sentences = {r.item_id: split_sentences(r.description) for r in results}
    flat = [sentence for r in results for sentence in sentences[r.item_id]]
    if not flat:
        return

    part_vectors = [embedder.embed_query(part) for part in parts]
    vectors = dict(zip(flat, embedder.embed_texts(flat), strict=True))
    for result in results:
        for shown, vector in zip(said, part_vectors, strict=True):
            if sentences[result.item_id]:
                best = max(sentences[result.item_id], key=lambda s: _dot(vector, vectors[s]))
                closeness = round(max(0.0, min(1.0, _dot(vector, vectors[best]))), 2)
                result.evidence.append(Evidence(said=shown, found=best, closeness=closeness))

    pairs = [pair for result in results for pair in result.evidence]
    stems = _stems(db, {word for p in pairs for word in _words(p.said) + _words(p.found)})
    for pair in pairs:
        found = {stems[word]: word for word in reversed(_words(pair.found)) if stems[word]}
        pair.shared = [
            SharedWord(said=word, found=found[stems[word]])
            for word in dict.fromkeys(_words(pair.said))
            if stems[word] in found
        ]


def _words(sentence: str) -> list[str]:
    return _WORD.findall(sentence)


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def _stems(db: Session, words: set[str]) -> dict[str, str | None]:
    """The form under which the keyword search indexes each word; None for stop words."""
    rows = db.execute(
        text(
            "select word, (ts_lexize('english_stem', lower(word)))[1] "
            "from unnest(cast(:words as text[])) as word"
        ),
        {"words": sorted(words)},
    )
    return dict(rows.tuples().all())
