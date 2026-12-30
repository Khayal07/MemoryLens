"""Item routes. Currently just "more like this" — catalog neighbours of a grounded
item. Public: no auth needed, no user data involved."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.ai.retriever import find_similar
from app.infra.db import get_db
from app.schemas.common import RowId
from app.schemas.items import ItemOut

router = APIRouter()


@router.get("/items/{item_id}/similar", response_model=list[ItemOut])
def similar(
    item_id: RowId,
    # Cap the fan-out so a caller can't request an unbounded neighbour scan.
    limit: int = Query(6, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[ItemOut]:
    return [ItemOut.of(item) for item in find_similar(db, item_id, k=limit)]
