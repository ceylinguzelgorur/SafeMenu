"""Alerjen uç noktaları (KARARLAR §7, §7.4). Sözleşme dışı uç nokta eklenmez.

Herkese açık liste ve arama Origin istemez; yönetim uç noktaları çerez ve yazma
isteklerinde Origin ister.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.security import CurrentAdmin, require_origin
from app.db import get_db
from app.schemas.allergen import (
    AllergenAdmin,
    AllergenIn,
    AllergenPublic,
    AllergenSearchIn,
    AllergenSearchOut,
)
from app.schemas.errors import error_responses
from app.services import allergen_search as service
from app.services import allergens as admin_service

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


admin_router = APIRouter(
    prefix="/api/admin/allergens",
    tags=["yönetim: alerjenler"],
    dependencies=[Depends(require_origin)],
    responses=error_responses(401, 403),
)


@admin_router.get("", response_model=list[AllergenAdmin])
def admin_list_allergens(db: DB, admin: CurrentAdmin):
    """Pasifler dahil tüm alerjenler, id sırası (sayfalamasız)."""
    return admin_service.list_admin(db)


@admin_router.post(
    "",
    response_model=AllergenAdmin,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(409, 422),
)
def admin_create_allergen(data: AllergenIn, db: DB, admin: CurrentAdmin):
    """Ek alerjen (is_regulated = false). Mevcut malzemeler bu alerjen için "yok" sayılır."""
    return admin_service.create(db, data, admin)


@admin_router.put(
    "/{allergen_id}",
    response_model=AllergenAdmin,
    responses=error_responses(404, 409, 422),
)
def admin_update_allergen(
    allergen_id: int, data: AllergenIn, db: DB, admin: CurrentAdmin
):
    """Yönetmelik alerjeninde yalnızca aliases değişebilir (409 REGULATED)."""
    return admin_service.update(db, allergen_id, data, admin)


@admin_router.post(
    "/{allergen_id}/deactivate",
    response_model=AllergenAdmin,
    responses=error_responses(404, 409, 422),
)
def admin_deactivate_allergen(allergen_id: int, db: DB, admin: CurrentAdmin):
    """Yönetmelik alerjeni 409 REGULATED; aktif malzemede kullanılan 409 IN_USE (BR-6)."""
    return admin_service.deactivate(db, allergen_id, admin)


@admin_router.post(
    "/{allergen_id}/activate",
    response_model=AllergenAdmin,
    responses=error_responses(404, 422),
)
def admin_activate_allergen(allergen_id: int, db: DB, admin: CurrentAdmin):
    """Yönetmelik alerjeni her zaman aktiftir; işlem etkisizdir."""
    return admin_service.activate(db, allergen_id, admin)
