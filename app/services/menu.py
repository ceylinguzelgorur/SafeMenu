"""Müşteri menüsü ve alerjen filtresi (FR-1.x, KARARLAR §6, BR-1..BR-3, BR-8, BR-9).

Yayın koşulu (BR-3, fail-closed) ve alerjen elemesi tek veritabanı sorgusunda,
NOT EXISTS ile yapılır (SDD §3, filtre sorgusu). İstemci hiçbir şey hesaplamaz.
Seçilen alerjenler loglanmaz ve saklanmaz (BR-14).

Karar tablosu (seçilen alerjen için yemekteki kayıt):
    içerir  -> her zaman gizli
    eser    -> switch açıkken gizli; kapalıyken listelenir, eser etiketi, rozet yok
    yok     -> listelenir, stoktaysa rozet
"""

from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import Select, and_, exists, not_, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.errors import BusinessValidationError
from app.models import (
    Allergen,
    Category,
    Ingredient,
    IngredientAllergen,
    Meal,
    MealIngredient,
    RiskLevel,
)
from app.schemas.allergen import AllergenRef
from app.schemas.meal import CategoryRef, MealPublic, MenuOut


def _published_meals() -> Select:
    """BR-3: aktif yemek, aktif kategori, en az 1 malzeme, malzemelerin hepsi aktif
    ve alerjen bilgisi girilmiş (en az bir alerjen satırı ya da no_allergen_declared)."""
    mi = aliased(MealIngredient)
    bad_mi = aliased(MealIngredient)
    bad_ing = aliased(Ingredient)
    any_row = aliased(IngredientAllergen)

    has_ingredient = exists().where(mi.meal_id == Meal.id)
    has_bad_ingredient = (
        exists()
        .where(bad_mi.meal_id == Meal.id, bad_ing.id == bad_mi.ingredient_id)
        .where(
            or_(
                bad_ing.is_active.is_(False),
                and_(
                    bad_ing.no_allergen_declared.is_(False),
                    not_(exists().where(any_row.ingredient_id == bad_ing.id)),
                ),
            )
        )
    )
    return (
        select(Meal, Category)
        .join(Category, Category.id == Meal.category_id)
        .where(Meal.is_active.is_(True), Category.is_active.is_(True))
        .where(has_ingredient, not_(has_bad_ingredient))
        .order_by(Category.sort_order, Meal.id)
    )


def _eliminated_by(allergen_ids: list[int], hide_trace: bool):
    """Seçilen alerjeni içeren (switch açıkken eser de) malzemesi olan yemek elenir."""
    mi = aliased(MealIngredient)
    ia = aliased(IngredientAllergen)
    risk = (
        ia.risk_level.in_([RiskLevel.CONTAINS, RiskLevel.TRACE])
        if hide_trace
        else ia.risk_level == RiskLevel.CONTAINS
    )
    return (
        exists()
        .where(mi.meal_id == Meal.id, ia.ingredient_id == mi.ingredient_id)
        .where(ia.allergen_id.in_(allergen_ids), risk)
    )


def _ingredient_names(db: Session, meal_ids: list[int]) -> dict[int, list[str]]:
    names: dict[int, list[str]] = defaultdict(list)
    if not meal_ids:
        return names
    rows = db.execute(
        select(MealIngredient.meal_id, Ingredient.name)
        .join(Ingredient, Ingredient.id == MealIngredient.ingredient_id)
        .where(MealIngredient.meal_id.in_(meal_ids))
        .order_by(MealIngredient.meal_id, Ingredient.id)
    )
    for meal_id, name in rows:
        names[meal_id].append(name)
    return names


def _trace_allergens(
    db: Session, meal_ids: list[int], allergen_ids: list[int]
) -> dict[int, list[AllergenRef]]:
    """BR-9: kalan yemeklerde yalnızca SEÇİLEN alerjenlerin eser kayıtları, id sırası."""
    traces: dict[int, list[AllergenRef]] = defaultdict(list)
    if not meal_ids:
        return traces
    rows = db.execute(
        select(MealIngredient.meal_id, Allergen.id, Allergen.name)
        .join(
            IngredientAllergen,
            IngredientAllergen.ingredient_id == MealIngredient.ingredient_id,
        )
        .join(Allergen, Allergen.id == IngredientAllergen.allergen_id)
        .where(
            MealIngredient.meal_id.in_(meal_ids),
            IngredientAllergen.allergen_id.in_(allergen_ids),
            IngredientAllergen.risk_level == RiskLevel.TRACE,
        )
        .distinct()
        .order_by(MealIngredient.meal_id, Allergen.id)
    )
    for meal_id, allergen_id, name in rows:
        traces[meal_id].append(AllergenRef(id=allergen_id, name=name))
    return traces


def _now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def _to_public(
    meal: Meal,
    category: Category,
    ingredients: list[str],
    is_safe: bool | None,
    trace: list[AllergenRef],
) -> MealPublic:
    return MealPublic(
        id=meal.id,
        name=meal.name,
        description=meal.description,
        price=meal.price,
        image_url=meal.image_url,
        category=CategoryRef(id=category.id, name=category.name),
        ingredients=ingredients,
        is_available=meal.is_available,
        is_safe=is_safe,
        trace_allergens=trace,
    )


def list_menu(db: Session) -> MenuOut:
    """GET /api/meals ("Alerjim YOK"): yayındaki tüm yemekler, tükendi dahil, is_safe = null."""
    rows = db.execute(_published_meals()).all()
    names = _ingredient_names(db, [m.id for m, _ in rows])
    meals = [_to_public(m, c, names[m.id], None, []) for m, c in rows]
    return MenuOut(generated_at=_now(), meals=meals)


def _check_allergens(db: Session, allergen_ids: list[int]) -> None:
    """Bilinmeyen ya da pasif kimlik sessizce yok sayılmaz: 422 unknown_reference."""
    active = set(
        db.scalars(
            select(Allergen.id).where(
                Allergen.id.in_(allergen_ids), Allergen.is_active.is_(True)
            )
        )
    )
    if active != set(allergen_ids):
        raise BusinessValidationError(
            [{"field": "allergen_ids", "rule": "unknown_reference"}]
        )


def filter_menu(db: Session, allergen_ids: list[int], hide_trace: bool) -> MenuOut:
    """POST /api/meals/filter. allergen_ids şemada tekilleştirilmiş ve sayısı denetlenmiştir."""
    _check_allergens(db, allergen_ids)
    query = _published_meals().where(not_(_eliminated_by(allergen_ids, hide_trace)))
    rows = db.execute(query).all()
    meal_ids = [m.id for m, _ in rows]
    names = _ingredient_names(db, meal_ids)
    traces = {} if hide_trace else _trace_allergens(db, meal_ids, allergen_ids)

    meals = []
    for meal, category in rows:
        trace = traces.get(meal.id, [])
        # BR-8: rozet yalnızca stokta ve seçilen alerjenler için eser kaydı yoksa.
        is_safe = meal.is_available and not trace
        meals.append(_to_public(meal, category, names[meal.id], is_safe, trace))
    return MenuOut(generated_at=_now(), meals=meals)
