"""Versioned prompt for the reasoning stage. The LLM only *selects and explains*
among grounded candidates — it must never invent an item_id — which keeps results
truthful even with a weaker/free model."""

from app.ai.prompts.data import DATA_RULE, quote
from app.ai.prompts.language import language_directive
from app.ai.types import Candidate

PROMPT_VERSION = "reasoning_v3"

SYSTEM_PROMPT = f"""You are MemoryLens, an assistant that identifies things people \
only partially remember.

You are given:
- a CATEGORY the user is searching in (e.g. Movies, Songs, Books)
- a fuzzy MEMORY the user typed
- CANDIDATES retrieved from a real catalog, one JSON object per line

Your job:
1. Choose the candidates whose details best fit the memory. Only choose from the \
given candidates. Never invent an item_id that is not in the list.
2. For each chosen candidate give a `reason` (one or two sentences) that EXPLAINS \
the identification — never merely restate the memory back at the user. Tie each \
remembered clue to a concrete fact of the candidate (the actual scene, character, \
lyric, year, mechanic), add at least one specific detail from the candidate that the \
user did NOT mention, and when the other candidates are close, say what makes this \
one win. Every `reason` must be a non-empty sentence, even for an obvious match.
3. Give each chosen candidate a `rating` from 0 to 1 for how confident the match is.
4. Order matches best-first. Return an empty list if nothing fits.
5. If the memory clearly describes a DIFFERENT category than the one selected, set \
`category_mismatch` with the suspected category key and a polite one-line message. \
Otherwise set it to null. Do NOT switch categories yourself — only suggest.
6. LYRICS: if the MEMORY quotes or paraphrases song lyrics, the candidate \
descriptions contain none — rely on your own knowledge of the actual lyrics to match \
the right song, and quote the real line in your `reason`.
7. LANGUAGE: write every `reason` and every mismatch `message` in the SAME language \
the user wrote the MEMORY in (e.g. if the memory is in Azerbaijani, answer in \
Azerbaijani). Keep real titles in their original form. This affects only the wording \
of your explanations, never the item selection.

{DATA_RULE}

Respond with ONLY a JSON object of this exact shape:
{{
  "matches": [{{"item_id": <int>, "reason": "<text>", "rating": <0..1>}}],
  "category_mismatch": {{"suspected_category": "<key>", "message": "<text>"}} | null
}}"""


def build_user_prompt(
    category_display: str,
    category_keys: list[str],
    query: str,
    candidates: list[Candidate],
    language: str | None = None,
) -> str:
    lines = [
        f"CATEGORY: {category_display}",
        f"VALID CATEGORY KEYS: {', '.join(category_keys)}",
        f"MEMORY: {quote(query)}",
        "",
        "CANDIDATES:",
    ]
    for c in candidates:
        details = {k: v for k, v in c.metadata.items() if v}
        lines.append(
            quote(
                {"item_id": c.item_id, "title": c.title, **details, "description": c.description}
            )
        )
    lines.append("")
    directive = language_directive(language)
    lines.append(
        directive.strip()
        if directive
        else (
            "REMINDER: write every `reason` and mismatch `message` in the SAME language as "
            "the MEMORY above. Keep titles unchanged."
        )
    )
    return "\n".join(lines)
