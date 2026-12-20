"""Seed yükleyici (KARARLAR §11, SDD §3.5).

Kullanım:
    python -m app.seed reference   # 14 yönetmelik alerjeni + admin (her ortamda)
    python -m app.seed demo        # 3 kategori, 31 malzeme, 19 yemek (production'da reddedilir)

Kurallar:
- İdempotent: kayıt adı (normalize edilmiş) zaten varsa dokunulmaz; ikinci çalıştırma
  hiçbir şey eklemez ve denetim kaydı yazmaz. Tek istisna: var olan demo yemeğinin
  fotoğrafı (image_url) boşsa dosyadaki fotoğraf eklenir (source=seed, update).
- Adlar app.services.normalization.normalize ile normalize edilir.
- Her yeni kayıt için source=seed denetim kaydı aynı işlemde yazılır (BR-13).
- ADMIN_PASSWORD en az 12 karakter olmalı, yoksa seed başlamaz; bcrypt ile saklanır
  (app.core.security.hash_password).
  Mevcut admin hesabının şifresi değiştirilmez.
- Kayıtlar JSON'daki sırayla eklenir; boş veritabanında id sırası = dosya sırası
  (Ek A ve tests/expected bu sıraya dayanır).
- Hata olursa hiçbir şey yazılmaz (tek işlem).
"""

import argparse
import json
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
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
from app.services import audit
from app.services.normalization import normalize

SEED_DIR = Path(__file__).resolve().parent.parent / "seed"
REFERENCE_FILE = SEED_DIR / "reference.json"
DEMO_FILE = SEED_DIR / "demo.json"
MIN_ADMIN_PASSWORD_LENGTH = 12


class SeedError(Exception):
    """Seed başlatılamadı ya da veri tutarsız; veritabanına hiçbir şey yazılmadı."""


@dataclass
class SeedSummary:
    created: dict[str, int] = field(default_factory=dict)
    existing: dict[str, int] = field(default_factory=dict)

    def count(self, kind: str, *, created: bool) -> None:
        target = self.created if created else self.existing
        target[kind] = target.get(kind, 0) + 1

    def __str__(self) -> str:
        kinds = list(dict.fromkeys([*self.created, *self.existing]))
        return ", ".join(
            f"{k}: {self.created.get(k, 0)} eklendi, {self.existing.get(k, 0)} zaten vardı"
            for k in kinds
        )


# --- Denetim kaydı için varlığın saklanan alanları (KARARLAR §7: hesaplanmış alan yok) ---


def _allergen_snapshot(a: Allergen) -> dict[str, Any]:
    return {
        "id": a.id,
        "name": a.name,
        "official_name": a.official_name,
        "aliases": list(a.aliases),
        "is_active": a.is_active,
    }


def _category_snapshot(c: Category) -> dict[str, Any]:
    return {
        "id": c.id,
        "name": c.name,
        "sort_order": c.sort_order,
        "is_active": c.is_active,
    }


def _ingredient_snapshot(
    i: Ingredient, links: list[IngredientAllergen]
) -> dict[str, Any]:
    return {
        "id": i.id,
        "name": i.name,
        "no_allergen_declared": i.no_allergen_declared,
        "is_active": i.is_active,
        "allergens": [
            {"allergen_id": link.allergen_id, "risk_level": link.risk_level.value}
            for link in links
        ],
    }


def _meal_snapshot(m: Meal, ingredient_ids: list[int]) -> dict[str, Any]:
    return {
        "id": m.id,
        "name": m.name,
        "description": m.description,
        "price": str(m.price),
        "image_url": m.image_url,
        "category_id": m.category_id,
        "is_available": m.is_available,
        "is_active": m.is_active,
        "ingredient_ids": ingredient_ids,
    }


def _record_create(
    db: Session, entity_type: EntityType, entity_id: int, name: str, after: dict
) -> None:
    audit.record(
        db,
        source=AuditSource.SEED,
        action=AuditAction.CREATE,
        entity_type=entity_type,
        entity_id=entity_id,
        entity_name=name,
        before=None,
        after=after,
    )


def _find(db: Session, model, name: str):
    return db.scalar(select(model).where(model.normalized_name == normalize(name)))


def _fill_missing_photo(
    db: Session, meal: Meal, image_url: str | None, summary: "SeedSummary"
) -> None:
    """Var olan demo yemeğinin fotoğrafı yoksa dosyadakini ekler (source=seed, update).

    Yalnızca image_url boşsa yazılır; yöneticinin girdiği fotoğrafa dokunulmaz. Dolu
    olduğu için ikinci çalıştırma hiçbir şey yazmaz (idempotent kalır).
    """
    if not image_url or meal.image_url is not None:
        return
    ingredient_ids = list(
        db.scalars(
            select(MealIngredient.ingredient_id)
            .where(MealIngredient.meal_id == meal.id)
            .order_by(MealIngredient.ingredient_id)
        )
    )
    before = _meal_snapshot(meal, ingredient_ids)
    meal.image_url = image_url
    db.flush()
    audit.record(
        db,
        source=AuditSource.SEED,
        action=AuditAction.UPDATE,
        entity_type=EntityType.MEAL,
        entity_id=meal.id,
        entity_name=meal.name,
        before=before,
        after=_meal_snapshot(meal, ingredient_ids),
    )
    summary.count("yemek fotoğrafı", created=True)


# --- Referans seed ----------------------------------------------------------------------


def _check_admin_password(password: str | None) -> str:
    if not password or len(password) < MIN_ADMIN_PASSWORD_LENGTH:
        raise SeedError(
            f"ADMIN_PASSWORD en az {MIN_ADMIN_PASSWORD_LENGTH} karakter olmalı; "
            ".env dosyasını kontrol edin. Seed başlatılmadı."
        )
    if len(password.encode("utf-8")) > 72:  # bcrypt sınırı
        raise SeedError("ADMIN_PASSWORD en fazla 72 bayt olabilir. Seed başlatılmadı.")
    return password


def load_reference(
    db: Session, data: dict, *, admin_email: str, admin_password: str | None
) -> SeedSummary:
    password = _check_admin_password(admin_password)
    summary = SeedSummary()
    try:
        for item in data["allergens"]:
            existing = _find(db, Allergen, item["name"])
            if existing is not None:
                summary.count("alerjen", created=False)
                continue
            allergen = Allergen(
                name=item["name"],
                normalized_name=normalize(item["name"]),
                official_name=item.get("official_name"),
                aliases=list(item.get("aliases", [])),
                is_regulated=bool(item.get("is_regulated", False)),
            )
            db.add(allergen)
            db.flush()
            db.refresh(allergen)
            _record_create(
                db,
                EntityType.ALLERGEN,
                allergen.id,
                allergen.name,
                _allergen_snapshot(allergen),
            )
            summary.count("alerjen", created=True)

        email = admin_email.strip().lower()
        if db.scalar(select(Admin).where(Admin.email == email)) is None:
            db.add(Admin(email=email, password_hash=hash_password(password)))
            db.flush()
            summary.count("admin", created=True)
        else:
            summary.count("admin", created=False)

        db.commit()
    except Exception:
        db.rollback()
        raise
    return summary


# --- Demo seed --------------------------------------------------------------------------


def load_demo(db: Session, data: dict, *, app_env: str) -> SeedSummary:
    if app_env == "production":
        raise SeedError(
            "APP_ENV=production iken demo verisi yüklenmez. Seed başlatılmadı."
        )

    summary = SeedSummary()
    try:
        categories: dict[str, Category] = {}
        for item in data["categories"]:
            category = _find(db, Category, item["name"])
            if category is None:
                category = Category(
                    name=item["name"],
                    normalized_name=normalize(item["name"]),
                    sort_order=item.get("sort_order", 0),
                )
                db.add(category)
                db.flush()
                db.refresh(category)
                _record_create(
                    db,
                    EntityType.CATEGORY,
                    category.id,
                    category.name,
                    _category_snapshot(category),
                )
                summary.count("kategori", created=True)
            else:
                summary.count("kategori", created=False)
            categories[item["name"]] = category

        allergens: dict[str, Allergen] = {}
        ingredients: dict[str, Ingredient] = {}
        for item in data["ingredients"]:
            ingredient = _find(db, Ingredient, item["name"])
            if ingredient is not None:
                summary.count("malzeme", created=False)
                ingredients[item["name"]] = ingredient
                continue

            rows = item.get("allergens", [])
            declared = bool(item.get("no_allergen_declared", False))
            if bool(rows) == declared:  # BR-4: satır XOR no_allergen_declared
                raise SeedError(
                    f"Malzeme '{item['name']}': ya alerjen satırı ya da "
                    "no_allergen_declared olmalı (BR-4)."
                )

            ingredient = Ingredient(
                name=item["name"],
                normalized_name=normalize(item["name"]),
                no_allergen_declared=declared,
            )
            db.add(ingredient)
            db.flush()
            links: list[IngredientAllergen] = []
            for row in rows:
                allergen_name = row["allergen"]
                if allergen_name not in allergens:
                    allergen = _find(db, Allergen, allergen_name)
                    if allergen is None:
                        raise SeedError(
                            f"Alerjen bulunamadı: '{allergen_name}'. "
                            "Önce 'python -m app.seed reference' çalıştırın."
                        )
                    allergens[allergen_name] = allergen
                link = IngredientAllergen(
                    ingredient_id=ingredient.id,
                    allergen_id=allergens[allergen_name].id,
                    risk_level=RiskLevel(row["risk"]),
                )
                db.add(link)
                links.append(link)
            db.flush()
            db.refresh(ingredient)
            _record_create(
                db,
                EntityType.INGREDIENT,
                ingredient.id,
                ingredient.name,
                _ingredient_snapshot(ingredient, links),
            )
            summary.count("malzeme", created=True)
            ingredients[item["name"]] = ingredient

        for item in data["meals"]:
            existing = _find(db, Meal, item["name"])
            if existing is not None:
                _fill_missing_photo(db, existing, item.get("image_url"), summary)
                summary.count("yemek", created=False)
                continue
            if not item["ingredients"]:  # BR-5
                raise SeedError(
                    f"Yemek '{item['name']}' en az 1 malzeme içermeli (BR-5)."
                )
            try:
                category = categories[item["category"]]
                meal_ingredients = [ingredients[n] for n in item["ingredients"]]
            except KeyError as exc:
                raise SeedError(
                    f"Yemek '{item['name']}' bilinmeyen bir kayda başvuruyor: {exc}"
                ) from None

            meal = Meal(
                name=item["name"],
                normalized_name=normalize(item["name"]),
                description=item.get("description"),
                price=Decimal(str(item["price"])),
                image_url=item.get("image_url"),
                category_id=category.id,
                is_available=bool(item.get("is_available", True)),
            )
            db.add(meal)
            db.flush()
            for ingredient in meal_ingredients:
                db.add(MealIngredient(meal_id=meal.id, ingredient_id=ingredient.id))
            db.flush()
            db.refresh(meal)
            _record_create(
                db,
                EntityType.MEAL,
                meal.id,
                meal.name,
                _meal_snapshot(meal, [i.id for i in meal_ingredients]),
            )
            summary.count("yemek", created=True)

        db.commit()
    except Exception:
        db.rollback()
        raise
    return summary


# --- Komut satırı -----------------------------------------------------------------------


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.seed", description=__doc__)
    parser.add_argument("kind", choices=["reference", "demo"])
    args = parser.parse_args(argv)

    # Geç import: --help için .env gerekmesin.
    from app.core.config import get_settings
    from app.db import get_engine

    settings = get_settings()
    try:
        with Session(get_engine()) as db:
            if args.kind == "reference":
                summary = load_reference(
                    db,
                    _read_json(REFERENCE_FILE),
                    admin_email=settings.admin_email,
                    admin_password=settings.admin_password,
                )
            else:
                summary = load_demo(db, _read_json(DEMO_FILE), app_env=settings.app_env)
    except SeedError as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        return 1
    print(f"Seed {args.kind} tamam. {summary}")
    return 0


if __name__ == "__main__":
    # Çıktı bir dosyaya yönlendirilince Windows kod sayfası (ör. cp1256) Türkçe
    # harfleri yazamaz; çıktı her ortamda UTF-8 olsun.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
