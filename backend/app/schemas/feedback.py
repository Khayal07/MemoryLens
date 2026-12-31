"""Feedback DTO."""

from typing import Literal

from pydantic import BaseModel

from app.schemas.common import RowId


class FeedbackRequest(BaseModel):
    search_id: RowId | None = None
    item_id: RowId
    vote: Literal[-1, 1]
