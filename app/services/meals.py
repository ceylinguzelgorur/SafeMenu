"""Yemek yönetimi iş kuralları (BR-5, BR-7, BR-13, KARARLAR §7.1-7.4).

Her yazma işlemi: değişikliği yap -> denetim kaydı ekle -> tek commit.
Değişiklik yoksa commit ve denetim kaydı yok (§7.1).

Kaydetme sırası: bilinmeyen kategori/malzeme 422 unknown_reference -> ad çakışması
409 NAME_EXISTS -> pasif bağımlılık 409 INACTIVE_DEPENDENCY (yalnızca yeni ya da aktif
yemekte; pasif yemekte yalnızca var olmaları aranır).
"""

from typing import Literal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BusinessValidationError, ConflictError, NotFoundError
from app.models import (
    Admin,
    Allergen,
    AuditAction,
    AuditSource,
    Category,
    EntityType,
    Ingredient,
    IngredientAllergen,
    Meal,
    MealIngredient,
    RiskLevel,
)
from app.schemas.allergen import AllergenRef
from app.schemas.meal import (
    MAX_DB_ID,
    CategoryRef,
    IngredientRef,
    MealAdmin,
    MealAllergenPreviewOut,
    MealIn,
)
from app.services import audit
from app.services.normalization import normalize

StatusFilter = Literal["all", "active", "inactive"]


# --- Yardımcılar -----------------------------------------------------------------


def _ingredients_by_meal(
    db: Session, meal_ids: list[int]
) -> dict[int, list[Ingredient]]:
    result: dict[int, list[Ingredient]] = {meal_id: [] for meal_id in meal_ids}
    if not meal_ids:
        return result
    rows = db.execute(
        select(MealIngredient.meal_id, Ingredient)
        .join(Ingredient, Ingredient.id == MealIngredient.ingredient_id)
        .where(MealIngredient.meal_id.in_(meal_ids))
        .order_by(MealIngredient.meal_id, Ingredient.id)
    )
    for meal_id, ingredient in rows:
        result[meal_id].append(ingredient)
    return result


def _admin_obj(
    meal: Meal, category: Category, ingredients: list[Ingredient]
) -> MealAdmin:
    return MealAdmin(
        id=meal.id,
        name=meal.name,
        description=meal.description,
        price=meal.price,
        image_url=meal.image_url,
        category=CategoryRef(id=category.id, name=category.name),
        ingredients=[IngredientRef(id=i.id, name=i.name) for i in ingredients],
        is_available=meal.is_available,
        is_active=meal.is_active,
    )


def _to_admin(db: Session, meal: Meal) -> MealAdmin:
    category = db.get(Category, meal.category_id)
    ingredients = _ingredients_by_meal(db, [meal.id])[meal.id]
    return _admin_obj(meal, category, ingredients)


def _snapshot(obj: MealAdmin) -> dict:
    """Denetim kaydı için saklanan alanlar (§7.3); seed'deki anlık görüntüyle aynı biçim."""
    data = obj.model_dump(mode="json")
    return {
        "id": data["id"],
        "name": data["name"],
        "description": data["description"],
        "price": data["price"],
        "image_url": data["image_url"],
        "category_id": data["category"]["id"],
        "ingredient_ids": [i["id"] for i in data["ingredients"]],
        "is_available": data["is_available"],
        "is_active": data["is_active"],
    }


def _get(db: Session, meal_id: int) -> Meal:
    meal = db.get(Meal, meal_id) if 1 <= meal_id <= MAX_DB_ID else None
    if meal is None:
        raise NotFoundError("Yemek bulunamadı.")
    return meal


def _detail(entity_type: str, obj: Category | Ingredient | Meal) -> dict:
    return {
        "entity_type": entity_type,
        "id": obj.id,
        "name": obj.name,
        "is_active": obj.is_active,
    }


def _name_conflict(existing: Meal) -> ConflictError:
    if existing.is_active:
        message = "Bu adla bir yemek zaten var."
    else:
        message = "Bu adla pasif bir yemek var. Geri açılsın mı?"
    return ConflictError(
        message, reason="NAME_EXISTS", details=[_detail("meal", existing)]
    )


def _ensure_name_free(
    db: Session, normalized: str, exclude_id: int | None = None
) -> None:
    stmt = select(Meal).where(Meal.normalized_name == normalized)
    if exclude_id is not None:
        stmt = stmt.where(Meal.id != exclude_id)
    existing = db.scalar(stmt)
    if existing is not None:
        raise _name_conflict(existing)


def _resolve_refs(db: Session, data: MealIn) -> tuple[Category, list[Ingredient]]:
    """Kategori ya da malzeme yoksa 422 unknown_reference (pasifler burada geçer)."""
    fields: list[dict[str, str]] = []
    category = db.get(Category, data.category_id)
    if category is None:
        fields.append({"field": "category_id", "rule": "unknown_reference"})
    ingredients = list(
        db.scalars(
            select(Ingredient)
            .where(Ingredient.id.in_(data.ingredient_ids))
            .order_by(Ingredient.id)
        )
    )
    if len(ingredients) != len(data.ingredient_ids):
        fields.append({"field": "ingredient_ids", "rule": "unknown_reference"})
    if fields:
        raise BusinessValidationError(fields)
    return category, ingredients


def _ensure_dependencies_active(
    category: Category, ingredients: list[Ingredient]
) -> None:
    """BR-7: aktif yemeğin kategorisi ve tüm malzemeleri aktif olmalı (409)."""
    details = []
    if not category.is_active:
        details.append(_detail("category", category))
    details += [_detail("ingredient", i) for i in ingredients if not i.is_active]
    if details:
        raise ConflictError(
            "Pasif kategori ya da malzeme var; önce onları aktifleştirin.",
            reason="INACTIVE_DEPENDENCY",
            details=details,
        )


def _commit(db: Session, normalized: str) -> None:
    """Eşzamanlı aynı ad (UNIQUE ihlali) da 409 olarak döner."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Meal).where(Meal.normalized_name == normalized))
        if existing is None:
            raise
        raise _name_conflict(existing) from None


def _record(
    db: Session,
    admin: Admin,
    action: AuditAction,
    meal: Meal,
    before: MealAdmin | None,
    after: MealAdmin,
) -> None:
    audit.record(
        db,
        source=AuditSource.ADMIN,
        admin_id=admin.id,
        action=action,
        entity_type=EntityType.MEAL,
        entity_id=meal.id,
        entity_name=meal.name,
        before=_snapshot(before) if before is not None else None,
        after=_snapshot(after),
    )


# --- Okuma -----------------------------------------------------------------------


def list_admin(
    db: Session, q: str | None = None, status: StatusFilter = "all"
) -> list[MealAdmin]:
    """Pasifler dahil; sıra kategorinin sort_order'ı, sonra yemek id (§7.1)."""
    stmt = (
        select(Meal, Category)
        .join(Category, Category.id == Meal.category_id)
        .order_by(Category.sort_order, Meal.id)
    )
    term = normalize(q or "")
    if term:
        stmt = stmt.where(Meal.normalized_name.contains(term, autoescape=True))
    if status == "active":
        stmt = stmt.where(Meal.is_active.is_(True))
    elif status == "inactive":
        stmt = stmt.where(Meal.is_active.is_(False))
    rows = list(db.execute(stmt))
    ingredients = _ingredients_by_meal(db, [meal.id for meal, _ in rows])
    return [_admin_obj(meal, category, ingredients[meal.id]) for meal, category in rows]


# --- Yazma -----------------------------------------------------------------------


def create(db: Session, data: MealIn, admin: Admin) -> MealAdmin:
    normalized = normalize(data.name)
    category, ingredients = _resolve_refs(db, data)
    _ensure_name_free(db, normalized)
    _ensure_dependencies_active(category, ingredients)  # yeni yemek aktif başlar

    meal = Meal(
        name=data.name,
        normalized_name=normalized,
        description=data.description,
        price=data.price,
        image_url=data.image_url,
        category_id=category.id,
        is_available=True,
        is_active=True,
        ingredient_links=[MealIngredient(ingredient_id=i.id) for i in ingredients],
    )
    db.add(meal)
    db.flush()
    after = _to_admin(db, meal)
    _record(db, admin, AuditAction.CREATE, meal, None, after)
    _commit(db, normalized)
    return after


def update(db: Session, meal_id: int, data: MealIn, admin: Admin) -> MealAdmin:
    meal = _get(db, meal_id)
    before = _to_admin(db, meal)
    normalized = normalize(data.name)
    category, ingredients = _resolve_refs(db, data)
    if normalized != meal.normalized_name:
        _ensure_name_free(db, normalized, exclude_id=meal.id)
    if meal.is_active:
        _ensure_dependencies_active(category, ingredients)

    wanted = [i.id for i in ingredients]
    unchanged = (
        data.name == meal.name
        and data.description == meal.description
        and data.price == meal.price
        and data.image_url == meal.image_url
        and data.category_id == meal.category_id
        and wanted == [i.id for i in before.ingredients]
    )
    if unchanged:
        return before  # değişiklik yok: commit ve denetim kaydı yok

    meal.name = data.name
    meal.normalized_name = normalized
    meal.description = data.description
    meal.price = data.price
    meal.image_url = data.image_url
    meal.category_id = category.id
    current = {link.ingredient_id: link for link in meal.ingredient_links}
    for ingredient_id, link in current.items():
        if ingredient_id not in wanted:
            meal.ingredient_links.remove(link)
    for ingredient_id in wanted:
        if ingredient_id not in current:
            meal.ingredient_links.append(MealIngredient(ingredient_id=ingredient_id))
    db.flush()
    after = _to_admin(db, meal)
    _record(db, admin, AuditAction.UPDATE, meal, before, after)
    _commit(db, normalized)
    return after


def deactivate(db: Session, meal_id: int, admin: Admin) -> MealAdmin:
    """Yemeği pasife almanın engeli yoktur (BR-6 yemeğe başvuranlar içindir)."""
    meal = _get(db, meal_id)
    before = _to_admin(db, meal)
    if not meal.is_active:
        return before
    meal.is_active = False
    return _save_flag(db, meal, before, admin, AuditAction.DEACTIVATE)


def activate(db: Session, meal_id: int, admin: Admin) -> MealAdmin:
    meal = _get(db, meal_id)
    before = _to_admin(db, meal)
    if meal.is_active:
        return before
    ingredients = list(
        db.scalars(
            select(Ingredient)
            .where(Ingredient.id.in_([i.id for i in before.ingredients]))
            .order_by(Ingredient.id)
        )
    )
    _ensure_dependencies_active(db.get(Category, meal.category_id), ingredients)
    meal.is_active = True
    return _save_flag(db, meal, before, admin, AuditAction.ACTIVATE)


def set_availability(
    db: Session, meal_id: int, is_available: bool, admin: Admin
) -> MealAdmin:
    meal = _get(db, meal_id)
    before = _to_admin(db, meal)
    if meal.is_available == is_available:
        return before
    meal.is_available = is_available
    return _save_flag(db, meal, before, admin, AuditAction.AVAILABILITY)


def _save_flag(
    db: Session, meal: Meal, before: MealAdmin, admin: Admin, action: AuditAction
) -> MealAdmin:
    db.flush()
    after = _to_admin(db, meal)
    _record(db, admin, action, meal, before, after)
    db.commit()
    return after


# --- Alerjen önizlemesi (yemek formu, salt okunur) -------------------------------


def preview_allergens(db: Session, ingredient_ids: list[int]) -> MealAllergenPreviewOut:
    """Seçilen malzemelerin alerjenleri (BR-2): içerir ve eser birlikteyse içerir.

    Pasif malzeme ve pasif alerjen de hesaba katılır: önizleme, formdaki malzemelerin
    kayıtlı alerjen bilgisini olduğu gibi gösterir. Bilinmeyen malzeme 422
    unknown_reference. Hiçbir şey yazılmaz.
    """
    if not ingredient_ids:
        return MealAllergenPreviewOut(contains=[], trace=[])
    found = set(
        db.scalars(select(Ingredient.id).where(Ingredient.id.in_(ingredient_ids)))
    )
    if len(found) != len(ingredient_ids):
        raise BusinessValidationError(
            [{"field": "ingredient_ids", "rule": "unknown_reference"}]
        )
    rows = db.execute(
        select(Allergen.id, Allergen.name, IngredientAllergen.risk_level)
        .join(IngredientAllergen, IngredientAllergen.allergen_id == Allergen.id)
        .where(IngredientAllergen.ingredient_id.in_(ingredient_ids))
        .distinct()
        .order_by(Allergen.id)
    )
    names: dict[int, str] = {}
    contains: set[int] = set()
    for allergen_id, name, risk_level in rows:
        names[allergen_id] = name
        if risk_level == RiskLevel.CONTAINS:
            contains.add(allergen_id)
    ordered = sorted(names)
    return MealAllergenPreviewOut(
        contains=[AllergenRef(id=i, name=names[i]) for i in ordered if i in contains],
        trace=[AllergenRef(id=i, name=names[i]) for i in ordered if i not in contains],
    )
