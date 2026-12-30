"""Query cleaning and validation, before retrieval or the LLM see the text. Injection
attempts are not filtered here: see prompts/data.py for how prompts keep them inert."""

MIN_LEN = 3
MAX_LEN = 1000


class QueryError(ValueError):
    """Raised when a query fails validation."""


def validate_query(raw: str) -> None:
    text = (raw or "").strip()
    if len(text) < MIN_LEN:
        raise QueryError(f"Query must be at least {MIN_LEN} characters.")
    if len(text) > MAX_LEN:
        raise QueryError(f"Query must be at most {MAX_LEN} characters.")


def clean_query(raw: str) -> str:
    return " ".join((raw or "").split())[:MAX_LEN]
