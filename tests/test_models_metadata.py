"""Modeller veritabanı olmadan doğru şemayı üretiyor mu (KARARLAR §4, SDD §3)."""

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

import app.models  # noqa: F401  (tüm tabloları metadata'ya kaydeder)
from app.db import Base

TABLES = Base.metadata.tables


def ddl() -> str:
    dialect = postgresql.dialect()
    parts = [str(CreateTable(t).compile(dialect=dialect)) for t in TABLES.values()]
    for t in TABLES.values():
        parts += [str(CreateIndex(i).compile(dialect=dialect)) for i in t.indexes]
    return "\n".join(parts)


def test_sekiz_tablo_var():
    assert set(TABLES) == {
        "admins",
        "categories",
        "allergens",
        "ingredients",
        "meals",
        "meal_ingredients",
        "ingredient_allergens",
        "audit_logs",
    }


def test_zaman_damgalari():
    for name, table in TABLES.items():
        assert "created_at" in table.c, name
        assert table.c.created_at.type.timezone, name
        if name == "audit_logs":
            assert "updated_at" not in table.c
        else:
            assert "updated_at" in table.c, name


def test_tum_fk_lar_restrict():
    fks = [fk for t in TABLES.values() for fk in t.foreign_keys]
    assert len(fks) == 6
    assert all(fk.ondelete == "RESTRICT" for fk in fks)


def test_audit_entity_id_fk_degil():
    assert not TABLES["audit_logs"].c.entity_id.foreign_keys


def test_normalized_name_benzersiz():
    for name in ("categories", "allergens", "ingredients", "meals"):
        assert TABLES[name].c.normalized_name.unique, name
    assert TABLES["admins"].c.email.unique


def test_kopru_tablolarinin_birincil_anahtari():
    assert {c.name for c in TABLES["meal_ingredients"].primary_key} == {
        "meal_id",
        "ingredient_id",
    }
    assert {c.name for c in TABLES["ingredient_allergens"].primary_key} == {
        "ingredient_id",
        "allergen_id",
    }


def test_postgres_ddl_kisitlar_ve_indeksler():
    sql = ddl()
    assert "CONSTRAINT ck_meals_price_non_negative CHECK (price >= 0)" in sql
    assert (
        "CONSTRAINT ck_categories_sort_order_non_negative CHECK (sort_order >= 0)"
        in sql
    )
    assert "ix_meal_ingredients_ingredient_id" in sql
    assert "ix_ingredient_allergens_allergen_id" in sql
    assert "ix_meals_category_id ON meals (category_id, is_active)" in sql
    assert "aliases TEXT[] DEFAULT '{}' NOT NULL" in sql
    assert "affected_meal_ids INTEGER[]" in sql
    assert "before JSONB" in sql


def test_iliskiler_cozuluyor():
    from sqlalchemy.orm import configure_mappers

    configure_mappers()


def test_enum_degerleri_kucuk_harf():
    risk = TABLES["ingredient_allergens"].c.risk_level.type
    assert risk.name == "risk_level"
    assert risk.enums == ["contains", "trace"]
    assert TABLES["audit_logs"].c.action.type.enums == [
        "create",
        "update",
        "deactivate",
        "activate",
        "availability",
    ]
