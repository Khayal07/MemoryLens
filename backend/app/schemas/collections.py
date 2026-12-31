"""Collection (saved-favourites) DTOs."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import RowId, SafeText
from app.schemas.items import ItemOut


class CollectionName(BaseModel):
    name: SafeText = Field(min_length=1, max_length=80, pattern=r"\S")


class AddItemRequest(BaseModel):
    item_id: RowId


class SavedItem(ItemOut):
    category: str


class CollectionOut(BaseModel):
    id: int
    name: str
    created_at: datetime
    items: list[SavedItem] = Field(default_factory=list)
