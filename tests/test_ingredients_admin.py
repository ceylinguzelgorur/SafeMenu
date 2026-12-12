"""Malzeme yönetimi (BR-4, BR-6, BR-13, KARARLAR §7.1-7.4)."""

from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import (
    Admin,
    Allergen,
    AuditLog,
    Category,
    Ingredient,
    IngredientAllergen,
    Meal,
    MealIngredient,
    RiskLevel,
)
from app.services.normalization import normalize

ADMIN = "/api/admin/ingredients"


@pytest.fixture
def admin(client, make_admin, login_as) -> Admin:
    a = make_admin()
    login_as(client, a)
    return a


def _allergen(db, name: str, is_active: bool = True) -> Allergen:
    a = Allergen(name=name, normalized_name=normalize(name), is_active=is_active)
    db.add(a)
    db.commit()
    return a


def _ingredient(db, name: str, allergens=(), is_active: bool = True) -> Ingredient:
    i = Ingredient(
        name=name,
        normalized_name=normalize(name),
        no_allergen_declared=not allergens,
        is_active=is_active,
        allergen_links=[
            IngredientAllergen(allergen_id=a.id, risk_level=risk)
            for a, risk in allergens
        ],
    )
    db.add(i)
    db.commit()
    return i


def _meal(db, name: str, ingredients, is_active: bool = True) -> Meal:
    cat = db.scalar(select(Category)) or Category(
        name="Ana yemekler", normalized_name="ana yemekler"
    )
    db.add(cat)
    db.flush()
    m = Meal(
        name=name,
        normalized_name=normalize(name),
        price=Decimal("100.00"),
        category_id=cat.id,
        is_active=is_active,
        ingredient_links=[MealIngredient(ingredient_id=i.id) for i in ingredients],
    )
    db.add(m)
    db.commit()
    return m


def _audits(db) -> list[AuditLog]:
    return list(db.scalars(select(AuditLog).order_by(AuditLog.id)))


@pytest.fixture
def allergens(db):
    """Gluten, Süt, Yumurta (aktif)."""
    return _allergen(db, "Gluten"), _allergen(db, "Süt"), _allergen(db, "Yumurta")


# --- Yetki ve Origin -------------------------------------------------------------


def test_cerezsiz_401(client):
    assert client.get(ADMIN).status_code == 401


def test_originsiz_yazma_403(client, admin):
    r = client.post(
        ADMIN, json={"name": "Un", "no_allergen_declared": True}, headers={"Origin": ""}
    )
    assert r.status_code == 403


# --- Oluşturma -------------------------------------------------------------------


def test_olusturma_201_ve_denetim(client, db, admin, allergens):
    gluten, sut, _ = allergens
    r = client.post(
        ADMIN,
        json={
            "name": "  Tam buğday unu ",
            "no_allergen_declared": False,
            "allergens": [
                {"allergen_id": sut.id, "risk_level": "trace"},
                {"allergen_id": gluten.id, "risk_level": "contains"},
            ],
        },
    )
    assert r.status_code == 201
    body = r.json()
    assert body == {
        "id": body["id"],
        "name": "Tam buğday unu",
        "no_allergen_declared": False,
        "is_active": True,
        "allergens": [  # allergen_id sırası
            {"allergen_id": gluten.id, "name": "Gluten", "risk_level": "contains"},
            {"allergen_id": sut.id, "name": "Süt", "risk_level": "trace"},
        ],
        "active_meal_count": 0,
    }
    assert db.get(Ingredient, body["id"]).normalized_name == "tam bugday unu"
    [log] = _audits(db)
    assert (log.action.value, log.entity_type.value, log.source.value) == (
        "create",
        "ingredient",
        "admin",
    )
    assert log.admin_id == admin.id and log.before is None
    assert log.after == {
        "id": body["id"],
        "name": "Tam buğday unu",
        "no_allergen_declared": False,
        "is_active": True,
        "allergens": [
            {"allergen_id": gluten.id, "risk_level": "contains"},
            {"allergen_id": sut.id, "risk_level": "trace"},
        ],
    }
    assert log.affected_meal_ids is None


def test_alerjen_icermez_olusturma(client, admin):
    r = client.post(ADMIN, json={"name": "Su", "no_allergen_declared": True})
    assert r.status_code == 201
    assert r.json()["allergens"] == []


@pytest.mark.parametrize(
    "body",
    [
        {"name": "Un"},  # ikisi de yok
        {"name": "Un", "no_allergen_declared": False, "allergens": []},
        {
            "name": "Un",
            "no_allergen_declared": True,
            "allergens": [{"allergen_id": 1, "risk_level": "contains"}],
        },  # ikisi birden
    ],
)
def test_br4_422(client, db, admin, allergens, body):
    r = client.post(ADMIN, json=body)
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "allergens", "rule": "BR-4"}]
    assert db.scalar(select(Ingredient)) is None


def test_ayni_alerjen_iki_kez_duplicate(client, admin, allergens):
    gluten = allergens[0]
    r = client.post(
        ADMIN,
        json={
            "name": "Un",
            "allergens": [
                {"allergen_id": gluten.id, "risk_level": "contains"},
                {"allergen_id": gluten.id, "risk_level": "trace"},
            ],
        },
    )
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "allergens", "rule": "duplicate"}]


def test_olmayan_alerjen_unknown_reference(client, admin):
    r = client.post(
        ADMIN,
        json={
            "name": "Un",
            "allergens": [{"allergen_id": 999, "risk_level": "contains"}],
        },
    )
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "allergens", "rule": "unknown_reference"}]


def test_pasif_alerjen_409_inactive_dependency(client, db, admin):
    pasif = _allergen(db, "Lupin", is_active=False)
    r = client.post(
        ADMIN,
        json={
            "name": "Un",
            "allergens": [{"allergen_id": pasif.id, "risk_level": "trace"}],
        },
    )
    assert r.status_code == 409
    assert r.json()["reason"] == "INACTIVE_DEPENDENCY"
    assert r.json()["details"] == [
        {"entity_type": "allergen", "id": pasif.id, "name": "Lupin", "is_active": False}
    ]


@pytest.mark.parametrize(
    "body,field,rule",
    [
        ({"name": "", "no_allergen_declared": True}, "name", "string_too_short"),
        ({"name": "x" * 81, "no_allergen_declared": True}, "name", "string_too_long"),
        ({"name": "Un", "no_allergen_declared": True, "x": 1}, "x", "extra_forbidden"),
    ],
)
def test_sema_422(client, admin, body, field, rule):
    r = client.post(ADMIN, json=body)
    assert r.status_code == 422
    assert {"field": field, "rule": rule} in r.json()["fields"]
    assert "input" not in r.text


@pytest.mark.xfail(
    strict=True,
    reason="KARARLAR §7.2: iç içe alan 'allergens[0].risk_level' biçiminde olmalı; "
    "app/core/errors.py::_field_name şu an 'allergens.0.risk_level' üretiyor (Ceylin'e bildirildi)",
)
def test_ic_ice_alan_adi_kararlar_bicimi(client, admin):
    r = client.post(
        ADMIN,
        json={"name": "Un", "allergens": [{"allergen_id": 1, "risk_level": "belki"}]},
    )
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "allergens[0].risk_level", "rule": "enum"}]


def test_ayni_ad_409_name_exists_pasif_dahil(client, db, admin):
    eski = _ingredient(db, "Göbek Marul", is_active=False)
    r = client.post(ADMIN, json={"name": "GÖBEK marul", "no_allergen_declared": True})
    assert r.status_code == 409
    body = r.json()
    assert body["reason"] == "NAME_EXISTS"
    assert body["message"] == "Bu adla pasif bir malzeme var. Geri açılsın mı?"
    assert body["details"] == [
        {
            "entity_type": "ingredient",
            "id": eski.id,
            "name": "Göbek Marul",
            "is_active": False,
        }
    ]


# --- Liste -----------------------------------------------------------------------


def test_liste_pasifler_dahil_ve_aktif_yemek_sayisi(client, db, admin, allergens):
    gluten = allergens[0]
    un = _ingredient(db, "Un", [(gluten, RiskLevel.CONTAINS)])
    su = _ingredient(db, "Su")
    eski = _ingredient(db, "Eski", is_active=False)
    _meal(db, "Ekmek", [un, su])
    _meal(db, "Pasif börek", [un], is_active=False)
    r = client.get(ADMIN)
    assert r.status_code == 200
    rows = {row["name"]: row for row in r.json()}
    assert [row["id"] for row in r.json()] == [un.id, su.id, eski.id]
    assert rows["Un"]["active_meal_count"] == 1  # pasif yemek sayılmaz
    assert rows["Su"]["active_meal_count"] == 1
    assert rows["Eski"]["is_active"] is False
    assert rows["Un"]["allergens"] == [
        {"allergen_id": gluten.id, "name": "Gluten", "risk_level": "contains"}
    ]


# --- Güncelleme ------------------------------------------------------------------


def test_guncelleme_alerjen_degisince_etkilenen_yemekler(client, db, admin, allergens):
    gluten, sut, _ = allergens
    un = _ingredient(db, "Un", [(gluten, RiskLevel.CONTAINS)])
    m1 = _meal(db, "Ekmek", [un])
    m2 = _meal(db, "Pide", [un])
    _meal(db, "Pasif börek", [un], is_active=False)
    r = client.put(
        f"{ADMIN}/{un.id}",
        json={
            "name": "Un",
            "allergens": [
                {"allergen_id": gluten.id, "risk_level": "contains"},
                {"allergen_id": sut.id, "risk_level": "trace"},
            ],
        },
    )
    assert r.status_code == 200
    assert [a["allergen_id"] for a in r.json()["allergens"]] == [gluten.id, sut.id]
    [log] = _audits(db)
    assert log.action.value == "update"
    assert log.affected_meal_ids == [m1.id, m2.id]  # yalnızca aktif yemekler
    assert log.before["allergens"] == [
        {"allergen_id": gluten.id, "risk_level": "contains"}
    ]
    assert log.after["allergens"] == [
        {"allergen_id": gluten.id, "risk_level": "contains"},
        {"allergen_id": sut.id, "risk_level": "trace"},
    ]


def test_risk_seviyesi_degisimi_de_alerjen_degisikligidir(client, db, admin, allergens):
    gluten = allergens[0]
    un = _ingredient(db, "Un", [(gluten, RiskLevel.CONTAINS)])
    m = _meal(db, "Ekmek", [un])
    r = client.put(
        f"{ADMIN}/{un.id}",
        json={
            "name": "Un",
            "allergens": [{"allergen_id": gluten.id, "risk_level": "trace"}],
        },
    )
    assert r.status_code == 200
    assert r.json()["allergens"][0]["risk_level"] == "trace"
    [log] = _audits(db)
    assert log.affected_meal_ids == [m.id]


def test_yalnizca_ad_degisince_affected_meal_ids_yok(client, db, admin):
    su = _ingredient(db, "Su")
    _meal(db, "Çorba", [su])
    r = client.put(
        f"{ADMIN}/{su.id}", json={"name": "İçme suyu", "no_allergen_declared": True}
    )
    assert r.status_code == 200
    [log] = _audits(db)
    assert log.affected_meal_ids is None
    assert (log.before["name"], log.after["name"]) == ("Su", "İçme suyu")


def test_degisiklik_yoksa_200_ve_kayit_yok(client, db, admin, allergens):
    gluten = allergens[0]
    un = _ingredient(db, "Un", [(gluten, RiskLevel.CONTAINS)])
    r = client.put(
        f"{ADMIN}/{un.id}",
        json={
            "name": "Un",
            "allergens": [{"allergen_id": gluten.id, "risk_level": "contains"}],
        },
    )
    assert r.status_code == 200
    assert _audits(db) == []


def test_guncellemede_baska_kaydin_adi_409(client, db, admin):
    _ingredient(db, "Su")
    tuz = _ingredient(db, "Tuz")
    r = client.put(
        f"{ADMIN}/{tuz.id}", json={"name": "SU", "no_allergen_declared": True}
    )
    assert r.status_code == 409
    assert r.json()["reason"] == "NAME_EXISTS"


def test_pasif_malzemede_pasif_alerjen_kaydedilebilir(client, db, admin):
    pasif_alerjen = _allergen(db, "Lupin", is_active=False)
    eski = _ingredient(db, "Eski", is_active=False)
    r = client.put(
        f"{ADMIN}/{eski.id}",
        json={
            "name": "Eski",
            "allergens": [{"allergen_id": pasif_alerjen.id, "risk_level": "trace"}],
        },
    )
    assert r.status_code == 200


@pytest.mark.parametrize("bad_id", [999, 2_147_483_648])
def test_olmayan_id_404(client, admin, bad_id):
    r = client.put(
        f"{ADMIN}/{bad_id}", json={"name": "Su", "no_allergen_declared": True}
    )
    assert r.status_code == 404


# --- Pasife alma / aktifleştirme -------------------------------------------------


def test_aktif_yemekte_kullanilan_pasife_alinamaz_409_in_use(client, db, admin):
    su = _ingredient(db, "Su")
    corba = _meal(db, "Çorba", [su])
    _meal(db, "Pasif çorba", [su], is_active=False)
    r = client.post(f"{ADMIN}/{su.id}/deactivate")
    assert r.status_code == 409
    body = r.json()
    assert body["reason"] == "IN_USE"
    assert body["message"] == "Bu malzeme 1 aktif yemekte kullanılıyor."
    assert body["details"] == [
        {"entity_type": "meal", "id": corba.id, "name": "Çorba", "is_active": True}
    ]
    assert db.get(Ingredient, su.id).is_active is True
    assert _audits(db) == []


def test_pasife_alma_ve_aktiflestirme_denetim(client, db, admin):
    su = _ingredient(db, "Su")
    _meal(db, "Pasif çorba", [su], is_active=False)  # pasif yemek engel değil
    r = client.post(f"{ADMIN}/{su.id}/deactivate")
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert client.post(f"{ADMIN}/{su.id}/deactivate").status_code == 200  # etkisiz
    r = client.post(f"{ADMIN}/{su.id}/activate")
    assert r.status_code == 200 and r.json()["is_active"] is True
    logs = _audits(db)
    assert [log.action.value for log in logs] == ["deactivate", "activate"]
    assert logs[0].after == {**logs[0].before, "is_active": False}


def test_pasif_alerjeni_olan_aktiflestirilemez_409(client, db, admin):
    lupin = _allergen(db, "Lupin")
    eski = _ingredient(db, "Eski", [(lupin, RiskLevel.TRACE)], is_active=False)
    lupin.is_active = False
    db.commit()
    r = client.post(f"{ADMIN}/{eski.id}/activate")
    assert r.status_code == 409
    assert r.json()["reason"] == "INACTIVE_DEPENDENCY"
    assert r.json()["details"][0]["id"] == lupin.id


def test_denetim_anlik_goruntusu_seed_ile_ayni_bicimde(client, db, admin, allergens):
    """§7.3: malzeme anlık görüntüsü seed'deki _ingredient_snapshot ile aynı biçimde."""
    from app.seed import _ingredient_snapshot

    gluten = allergens[0]
    un = _ingredient(db, "Un", [(gluten, RiskLevel.CONTAINS)])
    r = client.put(
        f"{ADMIN}/{un.id}",
        json={
            "name": "Beyaz un",
            "allergens": [{"allergen_id": gluten.id, "risk_level": "contains"}],
        },
    )
    assert r.status_code == 200
    [log] = _audits(db)
    db.refresh(un)
    assert log.after == _ingredient_snapshot(un, list(un.allergen_links))
