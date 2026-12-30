"""A catalog item on its own, without the query that found it."""

from pydantic import BaseModel, Field

from app.infra.models import Item


class ItemOut(BaseModel):
    item_id: int
    title: str
    description: str = ""
    image_url: str | None = None
    source_url: str | None = None
    metadata: dict = Field(default_factory=dict)

    @classmethod
    def of(cls, item: Item, **extra: str) -> "ItemOut":
        return cls(
            item_id=item.id,
            title=item.title,
            description=item.description or "",
            image_url=item.image_url,
            source_url=item.source_url,
            metadata=item.item_metadata,
            **extra,
        )
