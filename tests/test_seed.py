"""Seed yükleyici (KARARLAR §11, SDD §3.5, TC-SEC-013: idempotent, production'da demo
reddi, zayıf şifrede başlamama).

Testler gerçek seed dosyalarını yükler; sayılar seed/*.json'dan hesaplanır, elle yazılmaz.
"""

import json

import bcrypt
import pytest
from sqlalchemy import func, select

from app.models import (
    Admin,
    Allergen,
    AuditAction,
    AuditLog,
    AuditSource,
    Category,
    EntityType,
    Ingredient,
    IngredientAllergen,
    Meal,
    MealIngredient,
)
from app.seed import DEMO_FILE, REFERENCE_FILE, SeedError, load_demo, load_reference

PASSWORD = "test-admin-sifresi-12"
EMAIL = "Admin@SafeMenu.tr"

REF = json.loads(REFERENCE_FILE.read_text(encoding="utf-8"))
DEMO = json.loads(DEMO_FILE.read_text(encoding="utf-8"))


def _count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def _audit_count(db) -> int:
    return _count(db, AuditLog)


def _reference(db):
    return load_reference(db, REF, admin_email=EMAIL, admin_password=PASSWORD)


def _demo(db):
    return load_demo(db, DEMO, app_env="development")


# --- Referans ---------------------------------------------------------------------------


def test_reference_loads_allergens_in_file_order(db):
    _reference(db)
    allergens = list(db.scalars(select(Allergen).order_by(Allergen.id)))
    assert [a.name for a in allergens] == [a["name"] for a in REF["allergens"]]
    assert all(a.is_regulated and a.is_active for a in allergens)
    assert allergens[0].aliases == REF["allergens"][0]["aliases"]
    assert allergens[0].normalized_name == "gluten"


def test_reference_creates_admin_with_bcrypt_and_lowercase_email(db):
    _reference(db)
    admin = db.scalar(select(Admin))
    assert admin.email == "admin@safemenu.tr"
    assert admin.password_hash != PASSWORD
    assert bcrypt.checkpw(PASSWORD.encode(), admin.password_hash.encode())


def test_reference_writes_seed_audit_logs(db):
    _reference(db)
    logs = list(db.scalars(select(AuditLog).order_by(AuditLog.id)))
    assert len(logs) == len(REF["allergens"])  # admin için denetim kaydı yok
    assert all(log.source is AuditSource.SEED for log in logs)
    assert all(log.action is AuditAction.CREATE for log in logs)
    assert all(log.entity_type is EntityType.ALLERGEN for log in logs)
    assert all(log.admin_id is None and log.before is None for log in logs)
    assert logs[0].after["name"] == REF["allergens"][0]["name"]


def test_reference_is_idempotent(db):
    _reference(db)
    counts = (_count(db, Allergen), _count(db, Admin), _audit_count(db))
    summary = _reference(db)
    assert (_count(db, Allergen), _count(db, Admin), _audit_count(db)) == counts
    assert summary.created == {}


def test_reference_keeps_existing_admin_password(db):
    _reference(db)
    old_hash = db.scalar(select(Admin.password_hash))
    load_reference(db, REF, admin_email=EMAIL, admin_password="baska-bir-sifre-123")
    assert db.scalar(select(Admin.password_hash)) == old_hash


@pytest.mark.parametrize("password", [None, "", "kisa-sifre1"])
def test_reference_refuses_weak_password(db, password):
    with pytest.raises(SeedError):
        load_reference(db, REF, admin_email=EMAIL, admin_password=password)
    assert _count(db, Allergen) == 0
    assert _count(db, Admin) == 0


# --- Demo -------------------------------------------------------------------------------


def test_demo_loads_all_records(db):
    _reference(db)
    _demo(db)
    assert _count(db, Category) == len(DEMO["categories"])
    assert _count(db, Ingredient) == len(DEMO["ingredients"])
    assert _count(db, Meal) == len(DEMO["meals"])
    assert _count(db, MealIngredient) == sum(
        len(m["ingredients"]) for m in DEMO["meals"]
    )
    assert _count(db, IngredientAllergen) == sum(
        len(i.get("allergens", [])) for i in DEMO["ingredients"]
    )


def test_demo_keeps_file_order_and_fields(db):
    _reference(db)
    _demo(db)
    meals = list(db.scalars(select(Meal).order_by(Meal.id)))
    assert [m.name for m in meals] == [m["name"] for m in DEMO["meals"]]
    unavailable = [m.name for m in meals if not m.is_available]
    assert unavailable == [m["name"] for m in DEMO["meals"] if not m["is_available"]]
    declared = {
        i.name for i in db.scalars(select(Ingredient)) if i.no_allergen_declared
    }
    assert declared == {
        i["name"] for i in DEMO["ingredients"] if i.get("no_allergen_declared")
    }


def test_demo_writes_seed_audit_logs(db):
    _reference(db)
    before = _audit_count(db)
    _demo(db)
    expected = len(DEMO["categories"]) + len(DEMO["ingredients"]) + len(DEMO["meals"])
    assert _audit_count(db) - before == expected
    meal_log = db.scalar(
        select(AuditLog).where(AuditLog.entity_type == EntityType.MEAL).limit(1)
    )
    assert meal_log.source is AuditSource.SEED
    assert meal_log.after["ingredient_ids"]


def test_demo_is_idempotent(db):
    _reference(db)
    _demo(db)
    counts = [_count(db, m) for m in (Category, Ingredient, Meal, MealIngredient)]
    audits = _audit_count(db)
    summary = _demo(db)
    assert [
        _count(db, m) for m in (Category, Ingredient, Meal, MealIngredient)
    ] == counts
    assert _audit_count(db) == audits
    assert summary.created == {}


def test_demo_fills_missing_meal_photo_once(db):
    _reference(db)
    _demo(db)
    first = DEMO["meals"][0]
    meal = db.scalar(select(Meal).where(Meal.name == first["name"]))
    meal.image_url = None
    db.commit()
    audits = _audit_count(db)

    summary = _demo(db)
    db.refresh(meal)
    assert meal.image_url == first["image_url"]
    assert summary.created == {"yemek fotoğrafı": 1}
    assert _audit_count(db) == audits + 1
    log = db.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
    assert log.source is AuditSource.SEED
    assert log.action is AuditAction.UPDATE
    assert log.before["image_url"] is None
    assert log.after["image_url"] == first["image_url"]

    assert _demo(db).created == {}
    assert _audit_count(db) == audits + 1


def test_demo_keeps_photo_set_by_admin(db):
    _reference(db)
    _demo(db)
    meal = db.scalar(select(Meal).where(Meal.name == DEMO["meals"][0]["name"]))
    meal.image_url = "https://ornek.test/yonetici.jpg"
    db.commit()
    audits = _audit_count(db)
    _demo(db)
    db.refresh(meal)
    assert meal.image_url == "https://ornek.test/yonetici.jpg"
    assert _audit_count(db) == audits


def test_demo_refused_in_production(db):
    _reference(db)
    with pytest.raises(SeedError):
        load_demo(db, DEMO, app_env="production")
    assert _count(db, Meal) == 0


def test_demo_requires_reference_and_writes_nothing(db):
    with pytest.raises(SeedError):
        _demo(db)
    assert _count(db, Category) == 0
    assert _count(db, Ingredient) == 0
    assert _audit_count(db) == 0


def test_demo_rejects_ingredient_without_allergen_info(db):
    _reference(db)
    bad = {
        "categories": [{"name": "Test", "sort_order": 1}],
        "ingredients": [{"name": "Bilgisiz malzeme"}],
        "meals": [],
    }
    with pytest.raises(SeedError):
        load_demo(db, bad, app_env="development")
    assert _count(db, Category) == 0
