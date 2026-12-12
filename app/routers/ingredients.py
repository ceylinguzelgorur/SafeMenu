"""Malzeme yönetimi uç noktaları (KARARLAR §7, §7.4). Sözleşme dışı uç nokta eklenmez.

Çerez gerekir; yazma isteklerinde Origin zorunludur.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.security import CurrentAdmin, require_origin
from app.db import get_db
from app.schemas.errors import error_responses
from app.schemas.ingredient import IngredientAdmin, IngredientIn
from app.services import ingredients as service

DB = Annotated[Session, Depends(get_db)]

admin_router = APIRouter(
    prefix="/api/admin/ingredients",
    tags=["yönetim: malzemeler"],
    dependencies=[Depends(require_origin)],
    responses=error_responses(401, 403),
)


@admin_router.get("", response_model=list[IngredientAdmin])
def admin_list_ingredients(db: DB, admin: CurrentAdmin):
    """Pasifler dahil tüm malzemeler (id sırası, sayfalamasız)."""
    return service.list_admin(db)


@admin_router.post(
    "",
    response_model=IngredientAdmin,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(409, 422),
)
def admin_create_ingredient(data: IngredientIn, db: DB, admin: CurrentAdmin):
    """BR-4: alerjen satırı ya da no_allergen_declared (ikisinden biri). Pasif alerjen 409."""
    return service.create(db, data, admin)


@admin_router.put(
    "/{ingredient_id}",
    response_model=IngredientAdmin,
    responses=error_responses(404, 409, 422),
)
def admin_update_ingredient(
    ingredient_id: int, data: IngredientIn, db: DB, admin: CurrentAdmin
):
    """Alerjen satırları değişirse denetim kaydı etkilenen aktif yemekleri taşır."""
    return service.update(db, ingredient_id, data, admin)


@admin_router.post(
    "/{ingredient_id}/deactivate",
    response_model=IngredientAdmin,
    responses=error_responses(404, 409, 422),
)
def admin_deactivate_ingredient(ingredient_id: int, db: DB, admin: CurrentAdmin):
    """Aktif yemekte kullanılan malzeme pasife alınamaz (409 IN_USE, BR-6)."""
    return service.deactivate(db, ingredient_id, admin)


@admin_router.post(
    "/{ingredient_id}/activate",
    response_model=IngredientAdmin,
    responses=error_responses(404, 409, 422),
)
def admin_activate_ingredient(ingredient_id: int, db: DB, admin: CurrentAdmin):
    """Alerjenlerinden biri pasifse 409 INACTIVE_DEPENDENCY."""
    return service.activate(db, ingredient_id, admin)
