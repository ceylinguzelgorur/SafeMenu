"""Malzeme yönetimi iş kuralları (BR-4, BR-6, BR-13, KARARLAR §7.1-7.4).

Her yazma işlemi: değişikliği yap -> denetim kaydı ekle -> tek commit.
Değişiklik yoksa commit ve denetim kaydı yok (§7.1).

Kaydetme sırası: BR-4 (422) -> bilinmeyen alerjen 422 unknown_reference -> ad çakışması
409 NAME_EXISTS -> pasif alerjen 409 INACTIVE_DEPENDENCY (yalnızca yeni ya da aktif
malzemede; pasif malzemede yalnızca var olmaları aranır).
Alerjen satırları değişirse denetim kaydı etkilenen aktif yemekleri taşır (affected_meal_ids).
"""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BusinessValidationError, ConflictError, NotFoundError
from app.models import (
    Admin,
    Allergen,
    AuditAction,
    AuditSource,
    EntityType,
    Ingredient,
    IngredientAllergen,
    Meal,
    MealIngredient,
)
from app.schemas.ingredient import IngredientAdmin, IngredientAllergenOut, IngredientIn
from app.schemas.meal import MAX_DB_ID
from app.services import audit
from app.services.normalization import normalize

# --- Yardımcılar -----------------------------------------------------------------


def _detail(entity_type: str, obj: Allergen | Ingredient | Meal) -> dict:
    return {
        "entity_type": entity_type,
        "id": obj.id,
        "name": obj.name,
        "is_active": obj.is_active,
    }


def _links(db: Session, ingredient_ids: list[int]) -> dict[int, list[tuple]]:
    """Malzeme -> [(allergen_id, allergen_name, risk_level)], allergen_id sırasında."""
    result: dict[int, list[tuple]] = {i: [] for i in ingredient_ids}
    if not ingredient_ids:
        return result
    rows = db.execute(
        select(
            IngredientAllergen.ingredient_id,
            Allergen.id,
            Allergen.name,
            IngredientAllergen.risk_level,
        )
        .join(Allergen, Allergen.id == IngredientAllergen.allergen_id)
        .where(IngredientAllergen.ingredient_id.in_(ingredient_ids))
        .order_by(IngredientAllergen.ingredient_id, Allergen.id)
    )
    for ingredient_id, allergen_id, name, risk in rows:
        result[ingredient_id].append((allergen_id, name, risk))
    return result


def _active_meals(db: Session, ingredient_id: int) -> list[Meal]:
    """Malzemeyi kullanan aktif yemekler, id sırasında."""
    return list(
        db.scalars(
            select(Meal)
            .join(MealIngredient, MealIngredient.meal_id == Meal.id)
            .where(
                MealIngredient.ingredient_id == ingredient_id,
                Meal.is_active.is_(True),
            )
            .order_by(Meal.id)
        )
    )


def _admin_obj(
    ingredient: Ingredient, links: list[tuple], active_meal_count: int
) -> IngredientAdmin:
    return IngredientAdmin(
        id=ingredient.id,
        name=ingredient.name,
        no_allergen_declared=ingredient.no_allergen_declared,
        is_active=ingredient.is_active,
        allergens=[
            IngredientAllergenOut(allergen_id=a_id, name=name, risk_level=risk)
            for a_id, name, risk in links
        ],
        active_meal_count=active_meal_count,
    )


def _to_admin(db: Session, ingredient: Ingredient) -> IngredientAdmin:
    links = _links(db, [ingredient.id])[ingredient.id]
    return _admin_obj(ingredient, links, len(_active_meals(db, ingredient.id)))


def _snapshot(obj: IngredientAdmin) -> dict:
    """Denetim kaydı için saklanan alanlar (§7.3); seed'deki _ingredient_snapshot ile
    aynı biçim. Alerjen adı ve active_meal_count hesaplanmış alandır, girmez."""
    return {
        "id": obj.id,
        "name": obj.name,
        "no_allergen_declared": obj.no_allergen_declared,
        "is_active": obj.is_active,
        "allergens": [
            {"allergen_id": a.allergen_id, "risk_level": a.risk_level.value}
            for a in obj.allergens
        ],
    }


def _get(db: Session, ingredient_id: int) -> Ingredient:
    ingredient = (
        db.get(Ingredient, ingredient_id) if 1 <= ingredient_id <= MAX_DB_ID else None
    )
    if ingredient is None:
        raise NotFoundError("Malzeme bulunamadı.")
    return ingredient


def _name_conflict(existing: Ingredient) -> ConflictError:
    if existing.is_active:
        message = "Bu adla bir malzeme zaten var."
    else:
        message = "Bu adla pasif bir malzeme var. Geri açılsın mı?"
    return ConflictError(
        message, reason="NAME_EXISTS", details=[_detail("ingredient", existing)]
    )


def _ensure_name_free(
    db: Session, normalized: str, exclude_id: int | None = None
) -> None:
    stmt = select(Ingredient).where(Ingredient.normalized_name == normalized)
    if exclude_id is not None:
        stmt = stmt.where(Ingredient.id != exclude_id)
    existing = db.scalar(stmt)
    if existing is not None:
        raise _name_conflict(existing)


def _check_br4(data: IngredientIn) -> None:
    """BR-4: ya en az bir alerjen satırı ya da no_allergen_declared; ikisi birden olmaz."""
    if bool(data.allergens) == data.no_allergen_declared:
        raise BusinessValidationError([{"field": "allergens", "rule": "BR-4"}])


def _resolve_allergens(db: Session, data: IngredientIn) -> dict[int, Allergen]:
    """Gönderilen alerjenler yoksa 422 unknown_reference (pasifler burada geçer)."""
    wanted = [row.allergen_id for row in data.allergens]
    found = {
        a.id: a for a in db.scalars(select(Allergen).where(Allergen.id.in_(wanted)))
    }
    if len(found) != len(wanted):
        raise BusinessValidationError(
            [{"field": "allergens", "rule": "unknown_reference"}]
        )
    return found


def _ensure_allergens_active(allergens: list[Allergen]) -> None:
    inactive = sorted((a for a in allergens if not a.is_active), key=lambda a: a.id)
    if inactive:
        raise ConflictError(
            "Pasif alerjen seçilemez; önce alerjeni aktifleştirin.",
            reason="INACTIVE_DEPENDENCY",
            details=[_detail("allergen", a) for a in inactive],
        )


def _commit(db: Session, normalized: str) -> None:
    """Eşzamanlı aynı ad (UNIQUE ihlali) da 409 olarak döner."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(Ingredient).where(Ingredient.normalized_name == normalized)
        )
        if existing is None:
            raise
        raise _name_conflict(existing) from None


def _record(
    db: Session,
    admin: Admin,
    action: AuditAction,
    ingredient: Ingredient,
    before: IngredientAdmin | None,
    after: IngredientAdmin,
    affected_meal_ids: list[int] | None = None,
) -> None:
    audit.record(
        db,
        source=AuditSource.ADMIN,
        admin_id=admin.id,
        action=action,
        entity_type=EntityType.INGREDIENT,
        entity_id=ingredient.id,
        entity_name=ingredient.name,
        before=_snapshot(before) if before is not None else None,
        after=_snapshot(after),
        affected_meal_ids=affected_meal_ids,
    )


# --- Okuma -----------------------------------------------------------------------


def list_admin(db: Session) -> list[IngredientAdmin]:
    """Pasifler dahil tüm malzemeler, id sırasında (sayfalamasız)."""
    ingredients = list(db.scalars(select(Ingredient).order_by(Ingredient.id)))
    ids = [i.id for i in ingredients]
    links = _links(db, ids)
    counts = (
        dict(
            db.execute(
                select(MealIngredient.ingredient_id, func.count(Meal.id))
                .join(Meal, Meal.id == MealIngredient.meal_id)
                .where(MealIngredient.ingredient_id.in_(ids), Meal.is_active.is_(True))
                .group_by(MealIngredient.ingredient_id)
            ).all()
        )
        if ids
        else {}
    )
    return [_admin_obj(i, links[i.id], counts.get(i.id, 0)) for i in ingredients]


# --- Yazma -----------------------------------------------------------------------


def create(db: Session, data: IngredientIn, admin: Admin) -> IngredientAdmin:
    _check_br4(data)
    normalized = normalize(data.name)
    allergens = _resolve_allergens(db, data)
    _ensure_name_free(db, normalized)
    _ensure_allergens_active(list(allergens.values()))  # yeni malzeme aktif başlar

    ingredient = Ingredient(
        name=data.name,
        normalized_name=normalized,
        no_allergen_declared=data.no_allergen_declared,
        is_active=True,
        allergen_links=[
            IngredientAllergen(allergen_id=row.allergen_id, risk_level=row.risk_level)
            for row in data.allergens
        ],
    )
    db.add(ingredient)
    db.flush()
    after = _to_admin(db, ingredient)
    _record(db, admin, AuditAction.CREATE, ingredient, None, after)
    _commit(db, normalized)
    return after


def update(
    db: Session, ingredient_id: int, data: IngredientIn, admin: Admin
) -> IngredientAdmin:
    ingredient = _get(db, ingredient_id)
    before = _to_admin(db, ingredient)
    _check_br4(data)
    normalized = normalize(data.name)
    allergens = _resolve_allergens(db, data)
    if normalized != ingredient.normalized_name:
        _ensure_name_free(db, normalized, exclude_id=ingredient.id)
    if ingredient.is_active:
        _ensure_allergens_active(list(allergens.values()))

    wanted = {row.allergen_id: row.risk_level for row in data.allergens}
    current = {a.allergen_id: a.risk_level for a in before.allergens}
    rows_changed = wanted != current or (
        data.no_allergen_declared != ingredient.no_allergen_declared
    )
    if data.name == ingredient.name and not rows_changed:
        return before  # değişiklik yok: commit ve denetim kaydı yok

    ingredient.name = data.name
    ingredient.normalized_name = normalized
    ingredient.no_allergen_declared = data.no_allergen_declared
    links = {link.allergen_id: link for link in ingredient.allergen_links}
    for allergen_id, link in links.items():
        if allergen_id not in wanted:
            ingredient.allergen_links.remove(link)
        elif link.risk_level != wanted[allergen_id]:
            link.risk_level = wanted[allergen_id]
    for allergen_id, risk in wanted.items():
        if allergen_id not in links:
            ingredient.allergen_links.append(
                IngredientAllergen(allergen_id=allergen_id, risk_level=risk)
            )
    db.flush()
    after = _to_admin(db, ingredient)
    affected = (
        [m.id for m in _active_meals(db, ingredient.id)] if rows_changed else None
    )
    _record(db, admin, AuditAction.UPDATE, ingredient, before, after, affected)
    _commit(db, normalized)
    return after


def deactivate(db: Session, ingredient_id: int, admin: Admin) -> IngredientAdmin:
    """BR-6: aktif yemekte kullanılan malzeme pasife alınamaz (409 IN_USE)."""
    ingredient = _get(db, ingredient_id)
    before = _to_admin(db, ingredient)
    if not ingredient.is_active:
        return before
    meals = _active_meals(db, ingredient.id)
    if meals:
        raise ConflictError(
            f"Bu malzeme {len(meals)} aktif yemekte kullanılıyor.",
            reason="IN_USE",
            details=[_detail("meal", m) for m in meals],
        )
    ingredient.is_active = False
    return _save_flag(db, ingredient, before, admin, AuditAction.DEACTIVATE)


def activate(db: Session, ingredient_id: int, admin: Admin) -> IngredientAdmin:
    """Alerjenlerinden biri pasifse 409 INACTIVE_DEPENDENCY."""
    ingredient = _get(db, ingredient_id)
    before = _to_admin(db, ingredient)
    if ingredient.is_active:
        return before
    allergens = list(
        db.scalars(
            select(Allergen).where(
                Allergen.id.in_([a.allergen_id for a in before.allergens])
            )
        )
    )
    _ensure_allergens_active(allergens)
    ingredient.is_active = True
    return _save_flag(db, ingredient, before, admin, AuditAction.ACTIVATE)


def _save_flag(
    db: Session,
    ingredient: Ingredient,
    before: IngredientAdmin,
    admin: Admin,
    action: AuditAction,
) -> IngredientAdmin:
    db.flush()
    after = _to_admin(db, ingredient)
    _record(db, admin, action, ingredient, before, after)
    db.commit()
    return after
