"""Alerjen uç noktaları, herkese açık kısım (KARARLAR §7, §7.4). Arama Origin istemez."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.allergen import AllergenPublic, AllergenSearchIn, AllergenSearchOut
from app.schemas.errors import error_responses
from app.services import allergen_search as service

DB = Annotated[Session, Depends(get_db)]

public_router = APIRouter(prefix="/api/allergens", tags=["alerjenler"])


@public_router.get("", response_model=list[AllergenPublic])
def list_allergens(db: DB):
    """Aktif alerjenler, id sırası (yönetmelik sırası, sonra ek alerjenler)."""
    return service.list_public(db)


@public_router.post(
    "/search", response_model=AllergenSearchOut, responses=error_responses(422)
)
def search_allergens(data: AllergenSearchIn, db: DB):
    """Ad ve eş anlamlılarda kelime başı eşleşmesi. Boş liste = tanımlı değil (BR-11)."""
    return service.search(db, data.query)
