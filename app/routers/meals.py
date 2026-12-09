"""Müşteri menüsü uç noktaları (KARARLAR §7, §7.4). Çerez ve Origin istemez (filtre muaf)."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.errors import error_responses
from app.schemas.meal import MealFilterIn, MenuOut
from app.services import menu as service

DB = Annotated[Session, Depends(get_db)]

public_router = APIRouter(prefix="/api/meals", tags=["menü"])


@public_router.get("", response_model=MenuOut)
def list_meals(db: DB):
    """ "Alerjim YOK": yayındaki tüm yemekler (tükendi dahil), is_safe = null."""
    return service.list_menu(db)


@public_router.post("/filter", response_model=MenuOut, responses=error_responses(422))
def filter_meals(data: MealFilterIn, db: DB):
    """Seçilen alerjenlere göre menü. Bilinmeyen ya da pasif alerjen 422 unknown_reference."""
    return service.filter_menu(db, data.allergen_ids, data.hide_trace)
