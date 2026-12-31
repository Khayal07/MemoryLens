"""What the model may answer with, and one tolerant parser for all of it."""

import json
import re
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field, ValidationError

MAX_TITLE = 300  # anything longer is a paragraph in the wrong place
# *so* or **so**, but not M*A*S*H
_EMPHASIS = re.compile(r"(?<!\w)(\*{1,2})(?=\S)([^*\n]+)(?<=\S)\1(?!\w)")


class LLMOutputError(ValueError):
    """The reply holds no usable JSON object."""


def _text(value: object) -> str:
    # Postgres can store neither NUL characters nor half of a surrogate pair, and a model
    # can write both as escapes.
    text = str(value if value is not None else "").encode("utf-8", "ignore").decode()
    return _EMPHASIS.sub(r"\2", text.replace("\x00", "")).strip()


def _title(value: object) -> str:
    title = _text(value)
    return title if len(title) <= MAX_TITLE else ""


Text = Annotated[str, BeforeValidator(_text)]
Title = Annotated[str, BeforeValidator(_title)]


class Match(BaseModel):
    item_id: int
    reason: Text = ""
    rating: float = Field(ge=0.0, le=1.0)


def _valid_matches(value: object) -> list[Match]:
    """Keep the usable matches: one bad entry shouldn't cost the whole answer."""
    if value is None:
        return []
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


def _usable_mismatch(value: object) -> Mismatch | None:
    """A side remark: if it is malformed, the matches still count."""
    try:
        return Mismatch.model_validate(value)
    except ValidationError:
        return None


class Reasoning(BaseModel):
    matches: Annotated[list[Match], BeforeValidator(_valid_matches)] = Field(default_factory=list)
    category_mismatch: Annotated[Mismatch | None, BeforeValidator(_usable_mismatch)] = None


class Identification(BaseModel):
    """The title the model names from its own knowledge. Empty if it can't tell."""

    title: Title
    detail: Text = ""
    description: Text = ""
    reason: Text = ""
    confidence: float = Field(ge=0.0, le=1.0)
    confidence_reason: Text = ""


class SongGuess(BaseModel):
    title: Title = ""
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
