"""Yemek formu alerjen önizlemesi: POST /api/admin/meals/preview-allergens (BR-2, KARARLAR §7.4)."""

from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.models import (
    Admin,
    Allergen,
    AuditLog,
    Ingredient,
    IngredientAllergen,
    RiskLevel,
)
from app.services.normalization import normalize

URL = "/api/admin/meals/preview-allergens"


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


def _ingredient(
    db, name: str, rows: list[tuple[Allergen, RiskLevel]] = (), is_active: bool = True
) -> Ingredient:
    i = Ingredient(
        name=name,
        normalized_name=normalize(name),
        no_allergen_declared=not rows,
        is_active=is_active,
    )
    db.add(i)
    db.flush()
    for allergen, risk in rows:
        db.add(
            IngredientAllergen(
                ingredient_id=i.id, allergen_id=allergen.id, risk_level=risk
            )
        )
    db.commit()
    return i


@pytest.fixture
def data(db):
    """Gluten < Süt < Susam (id sırası); un: gluten içerir, susam eser;
    tereyağı: süt içerir; simit: susam içerir, gluten eser; zeytinyağı: alerjen yok."""
    gluten = _allergen(db, "Gluten")
    sut = _allergen(db, "Süt")
    susam = _allergen(db, "Susam")
    un = _ingredient(db, "Un", [(gluten, RiskLevel.CONTAINS), (susam, RiskLevel.TRACE)])
    tereyagi = _ingredient(db, "Tereyağı", [(sut, RiskLevel.CONTAINS)])
    simit = _ingredient(
        db, "Simit", [(susam, RiskLevel.CONTAINS), (gluten, RiskLevel.TRACE)]
    )
    yag = _ingredient(db, "Zeytinyağı")
    return SimpleNamespace(
        gluten=gluten,
        sut=sut,
        susam=susam,
        un=un,
        tereyagi=tereyagi,
        simit=simit,
        yag=yag,
    )


def _ref(a: Allergen) -> dict:
    return {"id": a.id, "name": a.name}


def _audits(db) -> list[AuditLog]:
    return list(db.scalars(select(AuditLog)))


def test_icerir_ve_eser_ayri_listelerde(client, db, admin, data):
    d = data
    r = client.post(URL, json={"ingredient_ids": [d.tereyagi.id, d.un.id]})
    assert r.status_code == 200
    assert r.json() == {
        "contains": [_ref(d.gluten), _ref(d.sut)],
        "trace": [_ref(d.susam)],
    }


def test_ayni_alerjen_ikisinde_de_varsa_yalnizca_contains_br2(client, db, admin, data):
    """Un: susam eser, Simit: susam içerir -> susam yalnızca contains.
    Simit: gluten eser, Un: gluten içerir -> gluten yalnızca contains."""
    d = data
    r = client.post(URL, json={"ingredient_ids": [d.un.id, d.simit.id]})
    assert r.status_code == 200
    assert r.json() == {"contains": [_ref(d.gluten), _ref(d.susam)], "trace": []}


def test_yalnizca_eser(client, db, admin, data):
    """Tek malzemede eser olan alerjen trace'te kalır; liste alerjen id sırasında."""
    d = data
    r = client.post(URL, json={"ingredient_ids": [d.simit.id]})
    assert r.json() == {"contains": [_ref(d.susam)], "trace": [_ref(d.gluten)]}


def test_alerjensiz_malzeme_bos_listeler(client, db, admin, data):
    d = data
    r = client.post(URL, json={"ingredient_ids": [d.yag.id]})
    assert r.status_code == 200
    assert r.json() == {"contains": [], "trace": []}


def test_bos_dizi_200(client, db, admin):
    r = client.post(URL, json={"ingredient_ids": []})
    assert r.status_code == 200
    assert r.json() == {"contains": [], "trace": []}


def test_pasif_malzeme_ve_pasif_alerjen_de_gosterilir(client, db, admin):
    """Önizleme kayıtlı bilgiyi gösterir; pasif yemeği düzenlerken de doğru olmalı."""
    eski = _allergen(db, "Eski alerjen", is_active=False)
    pasif = _ingredient(
        db, "Pasif malzeme", [(eski, RiskLevel.CONTAINS)], is_active=False
    )
    r = client.post(URL, json={"ingredient_ids": [pasif.id]})
    assert r.status_code == 200
    assert r.json() == {"contains": [_ref(eski)], "trace": []}


def test_bilinmeyen_malzeme_422_unknown_reference(client, db, admin, data):
    d = data
    r = client.post(URL, json={"ingredient_ids": [d.yag.id, 999_999]})
    assert r.status_code == 422
    assert r.json()["fields"] == [
        {"field": "ingredient_ids", "rule": "unknown_reference"}
    ]


def test_ayni_malzeme_iki_kez_422_duplicate(client, db, admin, data):
    d = data
    r = client.post(URL, json={"ingredient_ids": [d.yag.id, d.yag.id]})
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "ingredient_ids", "rule": "duplicate"}]


@pytest.mark.parametrize(
    "body,field,rule",
    [
        ({}, "ingredient_ids", "missing"),
        ({"ingredient_ids": [0]}, "ingredient_ids[0]", "greater_than_equal"),
        ({"ingredient_ids": [2_147_483_648]}, "ingredient_ids[0]", "less_than_equal"),
        ({"ingredient_ids": [], "renk": 1}, "renk", "extra_forbidden"),
    ],
)
def test_gecersiz_govde_422(client, db, admin, body, field, rule):
    r = client.post(URL, json=body)
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": field, "rule": rule}]


def test_hicbir_sey_yazmaz(client, db, admin, data):
    d = data
    client.post(URL, json={"ingredient_ids": [d.un.id]})
    assert _audits(db) == []


def test_origin_yoksa_403(client, db, admin, data):
    d = data
    r = client.post(URL, json={"ingredient_ids": [d.yag.id]}, headers={"Origin": ""})
    assert r.status_code == 403
    assert r.json()["code"] == "FORBIDDEN_ORIGIN"


def test_oturum_yoksa_401(client, db):
    r = client.post(URL, json={"ingredient_ids": []})
    assert r.status_code == 401
