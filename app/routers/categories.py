"""Kategori uç noktaları (KARARLAR §7, §7.3). Sözleşme dışı uç nokta eklenmez."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.security import CurrentAdmin, require_origin
from app.db import get_db
from app.schemas.category import CategoryAdmin, CategoryIn, CategoryPublic
from app.schemas.errors import error_responses
from app.services import categories as service
from app.services.categories import StatusFilter

DB = Annotated[Session, Depends(get_db)]

public_router = APIRouter(prefix="/api/categories", tags=["kategoriler"])

admin_router = APIRouter(
    prefix="/api/admin/categories",
    tags=["yönetim: kategoriler"],
    dependencies=[Depends(require_origin)],
    responses=error_responses(401, 403),
)


@public_router.get("", response_model=list[CategoryPublic])
def list_categories(db: DB):
    """Aktif kategoriler; sıralama sort_order, sonra id."""
    return service.list_public(db)


@admin_router.get(
    "", response_model=list[CategoryAdmin], responses=error_responses(422)
)
def admin_list_categories(
    db: DB,
    admin: CurrentAdmin,
    status_: Annotated[StatusFilter, Query(alias="status")] = "all",
):
    """Pasifler dahil tüm kategoriler (sayfalamasız)."""
    return service.list_admin(db, status_)


@admin_router.post(
    "",
    response_model=CategoryAdmin,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(409, 422),
)
def admin_create_category(data: CategoryIn, db: DB, admin: CurrentAdmin):
    return service.create(db, data, admin)


@admin_router.put(
    "/{category_id}",
    response_model=CategoryAdmin,
    responses=error_responses(404, 409, 422),
)
def admin_update_category(
    category_id: int, data: CategoryIn, db: DB, admin: CurrentAdmin
):
    return service.update(db, category_id, data, admin)


@admin_router.post(
    "/{category_id}/deactivate",
    response_model=CategoryAdmin,
    responses=error_responses(404, 409, 422),
)
def admin_deactivate_category(category_id: int, db: DB, admin: CurrentAdmin):
    """Aktif yemeği olan kategori pasife alınamaz (409 IN_USE, BR-6)."""
    return service.deactivate(db, category_id, admin)


@admin_router.post(
    "/{category_id}/activate",
    response_model=CategoryAdmin,
    responses=error_responses(404, 422),
)
def admin_activate_category(category_id: int, db: DB, admin: CurrentAdmin):
    return service.activate(db, category_id, admin)
