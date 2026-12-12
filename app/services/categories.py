"""Kategori iş kuralları (FR-2.11, BR-6, BR-13, KARARLAR §7.1-7.5).

Her yazma işlemi: değişikliği yap -> denetim kaydı ekle -> tek commit.
Değişiklik yoksa commit ve denetim kaydı yok (§7.2).
"""

from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import Admin, AuditAction, AuditSource, Category, EntityType, Meal
from app.schemas.category import CategoryAdmin, CategoryIn
from app.services import audit
from app.services.normalization import normalize

StatusFilter = Literal["all", "active", "inactive"]


def _active_meal_count_subquery():
    return (
        select(func.count(Meal.id))
        .where(Meal.category_id == Category.id, Meal.is_active.is_(True))
        .correlate(Category)
        .scalar_subquery()
    )


def _to_admin(db: Session, category: Category) -> CategoryAdmin:
    count = db.scalar(
        select(func.count(Meal.id)).where(
            Meal.category_id == category.id, Meal.is_active.is_(True)
        )
    )
    return CategoryAdmin(
        id=category.id,
        name=category.name,
        sort_order=category.sort_order,
        is_active=category.is_active,
        active_meal_count=count or 0,
    )


def _snapshot(admin_obj: CategoryAdmin) -> dict:
    """Denetim kaydı için saklanan alanlar (§7.3); seed'deki anlık görüntüyle aynı biçim.

    `active_meal_count` hesaplanmış alandır, anlık görüntüye girmez.
    """
    return {
        "id": admin_obj.id,
        "name": admin_obj.name,
        "sort_order": admin_obj.sort_order,
        "is_active": admin_obj.is_active,
    }


def _get(db: Session, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise NotFoundError("Kategori bulunamadı.")
    return category


def _name_conflict(existing: Category) -> ConflictError:
    if existing.is_active:
        message = "Bu adla bir kategori zaten var."
    else:
        message = "Bu adla pasif bir kategori var. Geri açılsın mı?"
    return ConflictError(
        message,
        reason="NAME_EXISTS",
        details=[
            {
                "entity_type": "category",
                "id": existing.id,
                "name": existing.name,
                "is_active": existing.is_active,
            }
        ],
    )


def _ensure_name_free(
    db: Session, normalized: str, exclude_id: int | None = None
) -> None:
    stmt = select(Category).where(Category.normalized_name == normalized)
    if exclude_id is not None:
        stmt = stmt.where(Category.id != exclude_id)
    existing = db.scalar(stmt)
    if existing is not None:
        raise _name_conflict(existing)


def _commit(db: Session, normalized: str) -> None:
    """Eşzamanlı aynı ad (UNIQUE ihlali) da 409 olarak döner."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(Category).where(Category.normalized_name == normalized)
        )
        if existing is None:
            raise
        raise _name_conflict(existing) from None


# --- Okuma -----------------------------------------------------------------------


def list_public(db: Session) -> list[Category]:
    return list(
        db.scalars(
            select(Category)
            .where(Category.is_active.is_(True))
            .order_by(Category.sort_order, Category.id)
        )
    )


def list_admin(db: Session, status: StatusFilter = "all") -> list[CategoryAdmin]:
    stmt = select(Category, _active_meal_count_subquery()).order_by(
        Category.sort_order, Category.id
    )
    if status == "active":
        stmt = stmt.where(Category.is_active.is_(True))
    elif status == "inactive":
        stmt = stmt.where(Category.is_active.is_(False))
    return [
        CategoryAdmin(
            id=c.id,
            name=c.name,
            sort_order=c.sort_order,
            is_active=c.is_active,
            active_meal_count=count or 0,
        )
        for c, count in db.execute(stmt)
    ]


# --- Yazma -----------------------------------------------------------------------


def create(db: Session, data: CategoryIn, admin: Admin) -> CategoryAdmin:
    normalized = normalize(data.name)
    _ensure_name_free(db, normalized)
    category = Category(
        name=data.name, normalized_name=normalized, sort_order=data.sort_order
    )
    db.add(category)
    db.flush()
    after = _to_admin(db, category)
    audit.record(
        db,
        source=AuditSource.ADMIN,
        admin_id=admin.id,
        action=AuditAction.CREATE,
        entity_type=EntityType.CATEGORY,
        entity_id=category.id,
        entity_name=category.name,
        before=None,
        after=_snapshot(after),
    )
    _commit(db, normalized)
    return after


def update(
    db: Session, category_id: int, data: CategoryIn, admin: Admin
) -> CategoryAdmin:
    category = _get(db, category_id)
    before = _to_admin(db, category)
    normalized = normalize(data.name)
    if normalized != category.normalized_name:
        _ensure_name_free(db, normalized, exclude_id=category.id)

    if (data.name, data.sort_order) == (category.name, category.sort_order):
        return before  # değişiklik yok: commit ve denetim kaydı yok

    category.name = data.name
    category.normalized_name = normalized
    category.sort_order = data.sort_order
    db.flush()
    after = _to_admin(db, category)
    audit.record(
        db,
        source=AuditSource.ADMIN,
        admin_id=admin.id,
        action=AuditAction.UPDATE,
        entity_type=EntityType.CATEGORY,
        entity_id=category.id,
        entity_name=category.name,
        before=_snapshot(before),
        after=_snapshot(after),
    )
    _commit(db, normalized)
    return after


def deactivate(db: Session, category_id: int, admin: Admin) -> CategoryAdmin:
    category = _get(db, category_id)
    before = _to_admin(db, category)
    if not category.is_active:
        return before

    active_meals = list(
        db.scalars(
            select(Meal)
            .where(Meal.category_id == category.id, Meal.is_active.is_(True))
            .order_by(Meal.id)
        )
    )
    if active_meals:  # BR-6
        raise ConflictError(
            f"Bu kategoride {len(active_meals)} aktif yemek var; önce yemekleri "
            "pasife alın ya da başka kategoriye taşıyın.",
            reason="IN_USE",
            details=[
                {"entity_type": "meal", "id": m.id, "name": m.name, "is_active": True}
                for m in active_meals
            ],
        )

    return _set_active(db, category, before, admin, active=False)


def activate(db: Session, category_id: int, admin: Admin) -> CategoryAdmin:
    category = _get(db, category_id)
    before = _to_admin(db, category)
    if category.is_active:
        return before
    # Kategorinin aktifleşmesi için bağımlılık yok (BR-7 yemek içindir).
    return _set_active(db, category, before, admin, active=True)


def _set_active(
    db: Session,
    category: Category,
    before: CategoryAdmin,
    admin: Admin,
    *,
    active: bool,
) -> CategoryAdmin:
    category.is_active = active
    db.flush()
    after = _to_admin(db, category)
    audit.record(
        db,
        source=AuditSource.ADMIN,
        admin_id=admin.id,
        action=AuditAction.ACTIVATE if active else AuditAction.DEACTIVATE,
        entity_type=EntityType.CATEGORY,
        entity_id=category.id,
        entity_name=category.name,
        before=_snapshot(before),
        after=_snapshot(after),
    )
    db.commit()
    return after
