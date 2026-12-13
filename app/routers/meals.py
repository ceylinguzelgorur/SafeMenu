"""Yemek uç noktaları (KARARLAR §7, §7.4).

Müşteri menüsü çerez ve Origin istemez (filtre muaf); yönetim uç noktaları çerez ve
yazma isteklerinde Origin ister. Sözleşme dışı uç nokta eklenmez.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import CurrentAdmin, require_origin
from app.db import get_db
from app.schemas.errors import error_responses
from app.schemas.meal import (
    MealAdmin,
    MealAllergenPreviewIn,
    MealAllergenPreviewOut,
    MealAvailabilityIn,
    MealFilterIn,
    MealIn,
    MenuOut,
)
from app.services import meals as admin_service
from app.services import menu as service
from app.services.meals import StatusFilter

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


admin_router = APIRouter(
    prefix="/api/admin/meals",
    tags=["yönetim: yemekler"],
    dependencies=[Depends(require_origin)],
    responses=error_responses(401, 403),
)


@admin_router.get("", response_model=list[MealAdmin], responses=error_responses(422))
def admin_list_meals(
    db: DB,
    admin: CurrentAdmin,
    q: Annotated[str | None, Query(examples=["salata"])] = None,
    status_: Annotated[StatusFilter, Query(alias="status")] = "all",
):
    """Pasifler dahil tüm yemekler (sayfalamasız). q adda alt metin arar (normalize)."""
    return admin_service.list_admin(db, q, status_)


@admin_router.post(
    "",
    response_model=MealAdmin,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(409, 422),
)
def admin_create_meal(data: MealIn, db: DB, admin: CurrentAdmin):
    """Kategori ve malzemeler aktif olmalı (409 INACTIVE_DEPENDENCY); en az 1 malzeme (BR-5)."""
    return admin_service.create(db, data, admin)


@admin_router.post(
    "/preview-allergens",
    response_model=MealAllergenPreviewOut,
    responses=error_responses(422),
)
def admin_preview_meal_allergens(
    data: MealAllergenPreviewIn, db: DB, admin: CurrentAdmin
):
    """Yemek formu için salt okunur alerjen önizlemesi (BR-2). Kaydetmez, denetim yazmaz.

    Bilinmeyen malzeme 422 unknown_reference; aynı malzeme iki kez 422 duplicate.
    """
    return admin_service.preview_allergens(db, data.ingredient_ids)


@admin_router.put(
    "/{meal_id}",
    response_model=MealAdmin,
    responses=error_responses(404, 409, 422),
)
def admin_update_meal(meal_id: int, data: MealIn, db: DB, admin: CurrentAdmin):
    """is_available bu yoldan değişmez. Pasif yemekte bağımlılıkların yalnızca varlığı aranır."""
    return admin_service.update(db, meal_id, data, admin)


@admin_router.post(
    "/{meal_id}/deactivate",
    response_model=MealAdmin,
    responses=error_responses(404, 422),
)
def admin_deactivate_meal(meal_id: int, db: DB, admin: CurrentAdmin):
    return admin_service.deactivate(db, meal_id, admin)


@admin_router.post(
    "/{meal_id}/activate",
    response_model=MealAdmin,
    responses=error_responses(404, 409, 422),
)
def admin_activate_meal(meal_id: int, db: DB, admin: CurrentAdmin):
    """Kategori ya da malzeme pasifse 409 INACTIVE_DEPENDENCY (BR-7)."""
    return admin_service.activate(db, meal_id, admin)


@admin_router.patch(
    "/{meal_id}/availability",
    response_model=MealAdmin,
    responses=error_responses(404, 422),
)
def admin_set_meal_availability(
    meal_id: int, data: MealAvailabilityIn, db: DB, admin: CurrentAdmin
):
    return admin_service.set_availability(db, meal_id, data.is_available, admin)
