"""What a data source has to provide: items in one common shape."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class NormalizedItem:
    """Source-agnostic representation of one catalog entry."""

    external_id: str
    title: str
    description: str
    image_url: str | None = None
    source_url: str | None = None
    metadata: dict = field(default_factory=dict)


class CategoryAdapter(Protocol):
    def fetch(self, limit: int) -> Iterable[NormalizedItem]:
        ...

