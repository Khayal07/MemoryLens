"""What the model may answer with, and one tolerant parser for all of it."""

import json
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field, ValidationError


class LLMOutputError(ValueError):
    """The reply holds no usable JSON object."""


def _text(value: object) -> str:
    # Postgres can't store NUL characters, and a model can emit them as \u0000.
    return str(value if value is not None else "").replace("\x00", "").strip()


Text = Annotated[str, BeforeValidator(_text)]


class Match(BaseModel):
    item_id: int
    reason: Text = ""
    rating: float = Field(ge=0.0, le=1.0)


def _valid_matches(value: object) -> list[Match]:
    """Keep the usable matches: one bad entry shouldn't cost the whole answer."""
    if not isinstance(value, list):
        raise ValueError("matches must be a list")
    matches: dict[int, Match] = {}
    for entry in value:
        try:
            match = Match.model_validate(entry)
        except ValidationError:
            continue
        matches.setdefault(match.item_id, match)
    if value and not matches:
        raise ValueError("no usable match")
    return list(matches.values())


class Mismatch(BaseModel):
    suspected_category: Text
    message: Text = ""


class Reasoning(BaseModel):
    matches: Annotated[list[Match], BeforeValidator(_valid_matches)] = Field(default_factory=list)
    category_mismatch: Mismatch | None = None


class Identification(BaseModel):
    """The title the model names from its own knowledge. Empty if it can't tell."""

    title: Text
    detail: Text = ""
    description: Text = ""
    reason: Text = ""
    confidence: float = Field(ge=0.0, le=1.0)
    confidence_reason: Text = ""


class SongGuess(BaseModel):
    title: Text = ""
    artist: Text = ""
    description: Text = ""


class Clarification(BaseModel):
    question: Text = ""


class Clues(BaseModel):
    clues: list[Text]


def parse_reply[M: BaseModel](raw: str, model: type[M]) -> M:
    """Read the JSON object in a reply, also when it is wrapped in prose or a code fence."""
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end < start:
        raise LLMOutputError("no JSON object in the reply")
    try:
        return model.model_validate(json.loads(raw[start : end + 1]))
    except ValueError as exc:  # JSON and validation errors
        raise LLMOutputError(f"unusable {model.__name__} reply") from exc
