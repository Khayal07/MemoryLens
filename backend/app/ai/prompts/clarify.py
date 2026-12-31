"""The one question that would best narrow the memory down. It is asked with every search
and shown only if the result is uncertain. The answer becomes part of a new search."""

from app.ai.prompts.data import DATA_RULE, quote
from app.ai.prompts.language import language_directive

SYSTEM_PROMPT = """You help narrow down a vague memory of a {category}.
The catalog search was inconclusive. Ask exactly ONE short clarifying question whose \
answer would best help identify the {category} — pick the detail that most cleanly \
separates the likely candidates (era, country or language, genre, a plot element, \
a person involved, where the user encountered it…).

Rules: one question only, under 15 words, no lists of options, and never mention or \
suggest any specific title. The answer is added to the memory without the question, so ask \
what, who, where or when, and never something that is answered with yes or no. \
Write the question in the SAME language the MEMORY is written in \
(e.g. Azerbaijani memory → Azerbaijani question).

""" + DATA_RULE + """

Respond with ONLY a JSON object of this exact shape:
{{"question": "<the one clarifying question, or empty string if nothing useful to ask>"}}"""


def build_user_prompt(
    category_display: str, query: str, candidate_titles: list[str], language: str | None = None
) -> str:
    return (
        f"CATEGORY: {category_display}\nMEMORY: {quote(query)}\n"
        f"WEAK CANDIDATES: {quote(candidate_titles)}"
        f"{language_directive(language)}"
    )
