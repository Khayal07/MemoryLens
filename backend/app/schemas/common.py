"""Field types shared by the request schemas."""

from typing import Annotated

from pydantic import AfterValidator, Field


def _storable(value: str) -> str:
    """Postgres can't store NUL bytes, and lone surrogates can't be encoded at all."""
    if "\x00" in value:
        raise ValueError("must not contain NUL characters")
    try:
        value.encode()
    except UnicodeEncodeError:
        raise ValueError("must be valid text") from None
    return value


SafeText = Annotated[str, AfterValidator(_storable)]
# Ids are Postgres integers. Anything larger would fail inside the database.
RowId = Annotated[int, Field(ge=1, le=2**31 - 1)]
