"""Yemek yönetimi (BR-3, BR-5, BR-7, BR-13, KARARLAR §7.1-7.4)."""

from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import (
    Admin,
    AuditLog,
    Category,
    Ingredient,
    Meal,
    MealIngredient,
)
from app.services.normalization import normalize

ADMIN = "/api/admin/meals"


@pytest.fixture
def admin(client, make_admin, login_as) -> Admin:
    a = make_admin()
    login_as(client, a)
    return a


def _category(db, name: str, sort_order: int = 0, is_active: bool = True) -> Category:
    c = Category(
        name=name,
        normalized_name=normalize(name),
        sort_order=sort_order,
        is_active=is_active,
    )
    db.add(c)
    db.commit()
    return c


def _ingredient(db, name: str, is_active: bool = True) -> Ingredient:
    i = Ingredient(
        name=name,
        normalized_name=normalize(name),
        no_allergen_declared=True,
        is_active=is_active,
    )
    db.add(i)
    db.commit()
    return i


def _meal(
    db,
    category: Category,
    name: str,
    ingredients: list[Ingredient],
    is_active: bool = True,
) -> Meal:
    m = Meal(
        name=name,
        normalized_name=normalize(name),
        price=Decimal("100.00"),
        category_id=category.id,
        is_active=is_active,
        ingredient_links=[MealIngredient(ingredient_id=i.id) for i in ingredients],
    )
    db.add(m)
    db.commit()
    return m


def _audits(db) -> list[AuditLog]:
    return list(db.scalars(select(AuditLog).order_by(AuditLog.id)))


@pytest.fixture
def data(db):
    """Ana yemekler + 3 aktif malzeme."""
    cat = _category(db, "Ana yemekler", sort_order=1)
    marul = _ingredient(db, "Göbek marul")
    tavuk = _ingredient(db, "Izgara tavuk")
    yag = _ingredient(db, "Zeytinyağı")
    return cat, marul, tavuk, yag


def _payload(cat, *ingredients, **extra) -> dict:
    body = {
        "name": "Izgara Tavuk Salata",
        "description": "Tavuklu ve marullu taze salata",
        "price": "250",
        "image_url": None,
        "category_id": cat.id,
        "ingredient_ids": [i.id for i in ingredients],
    }
    return body | extra


# --- Oluşturma -------------------------------------------------------------------


def test_olusturma_201_admin_yemegi_ve_denetim(client, db, admin, data):
    cat, marul, tavuk, yag = data
    r = client.post(ADMIN, json=_payload(cat, yag, marul, tavuk))
    assert r.status_code == 201
    body = r.json()
    assert body == {
        "id": body["id"],
        "name": "Izgara Tavuk Salata",
        "description": "Tavuklu ve marullu taze salata",
        "price": "250.00",
        "image_url": None,
        "category": {"id": cat.id, "name": "Ana yemekler"},
        "ingredients": [  # id sırası
            {"id": marul.id, "name": "Göbek marul"},
            {"id": tavuk.id, "name": "Izgara tavuk"},
            {"id": yag.id, "name": "Zeytinyağı"},
        ],
        "is_available": True,
        "is_active": True,
    }
    assert db.get(Meal, body["id"]).normalized_name == "izgara tavuk salata"

    [log] = _audits(db)
    assert (log.action.value, log.entity_type.value, log.source.value) == (
        "create",
        "meal",
        "admin",
    )
    assert log.admin_id == admin.id
    assert log.entity_name == "Izgara Tavuk Salata"
    assert log.before is None
    assert log.after == {
        "id": body["id"],
        "name": "Izgara Tavuk Salata",
        "description": "Tavuklu ve marullu taze salata",
        "price": "250.00",
        "image_url": None,
        "category_id": cat.id,
        "ingredient_ids": [marul.id, tavuk.id, yag.id],
        "is_available": True,
        "is_active": True,
    }


def test_yeni_yemek_musteri_menusunde_gorunur(client, db, admin, data):
    cat, marul, *_ = data
    client.post(ADMIN, json=_payload(cat, marul))
    names = [m["name"] for m in client.get("/api/meals").json()["meals"]]
    assert names == ["Izgara Tavuk Salata"]


def test_bos_image_url_null_sayilir(client, db, admin, data):
    cat, marul, *_ = data
    r = client.post(ADMIN, json=_payload(cat, marul, image_url="   "))
    assert r.status_code == 201
    assert r.json()["image_url"] is None


@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
def test_bos_description_null_sayilir(client, db, admin, data, blank):
    """KARARLAR v0.8 §7.1: isteğe bağlı metin boşsa null saklanır ve döner."""
    cat, marul, *_ = data
    r = client.post(ADMIN, json=_payload(cat, marul, description=blank))
    assert r.status_code == 201
    assert r.json()["description"] is None
    assert db.get(Meal, r.json()["id"]).description is None
    assert _audits(db)[-1].after["description"] is None


def test_bos_description_degisiklik_sayilmaz(client, db, admin, data):
    """null açıklamalı yemeğe "  " göndermek değişiklik değildir: denetim kaydı yok."""
    cat, marul, *_ = data
    meal_id = client.post(ADMIN, json=_payload(cat, marul, description=None)).json()[
        "id"
    ]
    before = len(_audits(db))
    r = client.put(f"{ADMIN}/{meal_id}", json=_payload(cat, marul, description="  "))
    assert r.status_code == 200
    assert r.json()["description"] is None
    assert len(_audits(db)) == before


def test_ayni_normalize_ad_409_name_exists(client, db, admin, data):
    cat, marul, *_ = data
    existing = _meal(db, cat, "Izgara Tavuk Salata", [marul], is_active=False)
    r = client.post(ADMIN, json=_payload(cat, marul, name="IZGARA TAVUK SALATA"))
    assert r.status_code == 409
    body = r.json()
    assert body["reason"] == "NAME_EXISTS"
    assert body["details"] == [
        {
            "entity_type": "meal",
            "id": existing.id,
            "name": "Izgara Tavuk Salata",
            "is_active": False,
        }
    ]
    assert "pasif" in body["message"]
    assert _audits(db) == []


@pytest.mark.parametrize(
    ("extra", "field", "rule"),
    [
        ({"ingredient_ids": []}, "ingredient_ids", "BR-5"),
        ({"name": "   "}, "name", "string_too_short"),
        ({"name": "x" * 101}, "name", "string_too_long"),
        ({"description": "x" * 501}, "description", "string_too_long"),
        ({"price": "-1"}, "price", "greater_than_equal"),
        ({"price": "100000000"}, "price", "less_than_equal"),
        ({"price": "12.345"}, "price", "decimal_max_places"),
        (
            {"image_url": "http://ornek.com/a.jpg"},
            "image_url",
            "string_pattern_mismatch",
        ),
        ({"category_id": 0}, "category_id", "greater_than_equal"),
        ({"is_available": False}, "is_available", "extra_forbidden"),
    ],
)
def test_olusturma_422(client, db, admin, data, extra, field, rule):
    cat, marul, *_ = data
    r = client.post(ADMIN, json=_payload(cat, marul, **extra))
    assert r.status_code == 422
    assert {"field": field, "rule": rule} in r.json()["fields"]
    assert db.scalar(select(Meal)) is None
    assert _audits(db) == []


def test_tekrarlayan_malzeme_422_duplicate(client, db, admin, data):
    cat, marul, *_ = data
    r = client.post(ADMIN, json=_payload(cat, ingredient_ids=[marul.id, marul.id]))
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "ingredient_ids", "rule": "duplicate"}]


def test_eksik_alan_422_ve_deger_yansimaz(client, db, admin, data):
    cat, marul, *_ = data
    body = _payload(cat, marul, image_url="javascript:alert(1)")
    del body["price"]
    r = client.post(ADMIN, json=body)
    assert r.status_code == 422
    assert {"field": "price", "rule": "missing"} in r.json()["fields"]
    assert "javascript" not in r.text


def test_olmayan_kategori_ve_malzeme_422_unknown_reference(client, db, admin, data):
    cat, marul, *_ = data
    r = client.post(
        ADMIN,
        json=_payload(cat, category_id=9999, ingredient_ids=[marul.id, 9999]),
    )
    assert r.status_code == 422
    assert r.json()["fields"] == [
        {"field": "category_id", "rule": "unknown_reference"},
        {"field": "ingredient_ids", "rule": "unknown_reference"},
    ]


def test_pasif_kategori_ya_da_malzeme_409_inactive_dependency(client, db, admin, data):
    _, marul, *_ = data
    eski = _category(db, "Eski", is_active=False)
    pasif = _ingredient(db, "Pasif malzeme", is_active=False)
    r = client.post(ADMIN, json=_payload(eski, marul, pasif))
    assert r.status_code == 409
    body = r.json()
    assert body["reason"] == "INACTIVE_DEPENDENCY"
    assert body["details"] == [
        {"entity_type": "category", "id": eski.id, "name": "Eski", "is_active": False},
        {
            "entity_type": "ingredient",
            "id": pasif.id,
            "name": "Pasif malzeme",
            "is_active": False,
        },
    ]
    assert db.scalar(select(Meal)) is None


def test_origin_yoksa_403_ve_kayit_yok(client, db, admin, data):
    cat, marul, *_ = data
    r = client.post(ADMIN, json=_payload(cat, marul), headers={"Origin": ""})
    assert r.status_code == 403
    assert db.scalar(select(Meal)) is None


def test_oturum_yoksa_401(client, db):
    for r in (
        client.get(ADMIN),
        client.post(ADMIN, json={}),
        client.patch(f"{ADMIN}/1/availability", json={"is_available": False}),
    ):
        assert r.status_code == 401
        assert r.json()["code"] == "UNAUTHENTICATED"


# --- Güncelleme ------------------------------------------------------------------


def test_guncelleme_malzeme_degisimi_ve_denetim(client, db, admin, data):
    cat, marul, tavuk, yag = data
    meal = _meal(db, cat, "Izgara Tavuk Salata", [marul, tavuk])
    r = client.put(
        f"{ADMIN}/{meal.id}",
        json=_payload(cat, tavuk, yag, name="Tavuk Salata", price=275.5),
    )
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Tavuk Salata"
    assert body["price"] == "275.50"
    assert [i["id"] for i in body["ingredients"]] == [tavuk.id, yag.id]
    links = db.scalars(
        select(MealIngredient.ingredient_id).where(MealIngredient.meal_id == meal.id)
    )
    assert sorted(links) == [tavuk.id, yag.id]

    [log] = _audits(db)
    assert log.action.value == "update"
    assert log.before["ingredient_ids"] == [marul.id, tavuk.id]
    assert log.before["price"] == "100.00"
    assert log.after["ingredient_ids"] == [tavuk.id, yag.id]
    assert log.after["name"] == "Tavuk Salata"


def test_degisiklik_yoksa_200_ve_denetim_yok(client, db, admin, data):
    cat, marul, tavuk, _ = data
    r = client.post(ADMIN, json=_payload(cat, marul, tavuk))
    meal_id = r.json()["id"]
    same = _payload(cat, tavuk, marul, name=" Izgara Tavuk Salata ", price="250.0")
    r = client.put(f"{ADMIN}/{meal_id}", json=same)
    assert r.status_code == 200
    assert [log.action.value for log in _audits(db)] == ["create"]


def test_guncelleme_son_malzemeyi_cikaramaz_br5(client, db, admin, data):
    cat, marul, *_ = data
    meal = _meal(db, cat, "Salata", [marul])
    r = client.put(f"{ADMIN}/{meal.id}", json=_payload(cat, name="Salata"))
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "ingredient_ids", "rule": "BR-5"}]


def test_guncelleme_baska_yemegin_adi_409(client, db, admin, data):
    cat, marul, *_ = data
    _meal(db, cat, "Mercimek Çorbası", [marul])
    meal = _meal(db, cat, "Salata", [marul])
    r = client.put(
        f"{ADMIN}/{meal.id}", json=_payload(cat, marul, name="mercimek corbasi")
    )
    assert r.status_code == 409
    assert r.json()["reason"] == "NAME_EXISTS"


def test_yalnizca_yazim_duzeltmesi_kendi_adiyla_cakismaz(client, db, admin, data):
    cat, marul, *_ = data
    meal = _meal(db, cat, "Mercimek Corbasi", [marul])
    r = client.put(
        f"{ADMIN}/{meal.id}", json=_payload(cat, marul, name="Mercimek Çorbası")
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Mercimek Çorbası"


def test_aktif_yemege_pasif_malzeme_eklenemez_409(client, db, admin, data):
    cat, marul, *_ = data
    meal = _meal(db, cat, "Salata", [marul])
    pasif = _ingredient(db, "Pasif malzeme", is_active=False)
    r = client.put(
        f"{ADMIN}/{meal.id}", json=_payload(cat, marul, pasif, name="Salata")
    )
    assert r.status_code == 409
    assert r.json()["reason"] == "INACTIVE_DEPENDENCY"
    assert _audits(db) == []


def test_pasif_yemekte_yalnizca_varlik_aranir(client, db, admin, data):
    cat, marul, *_ = data
    meal = _meal(db, cat, "Salata", [marul], is_active=False)
    eski = _category(db, "Eski", is_active=False)
    pasif = _ingredient(db, "Pasif malzeme", is_active=False)
    r = client.put(f"{ADMIN}/{meal.id}", json=_payload(eski, pasif, name="Salata"))
    assert r.status_code == 200
    assert r.json()["category"]["id"] == eski.id
    assert r.json()["is_active"] is False


def test_guncelleme_stok_durumunu_degistirmez(client, db, admin, data):
    cat, marul, *_ = data
    meal = _meal(db, cat, "Salata", [marul])
    client.patch(f"{ADMIN}/{meal.id}/availability", json={"is_available": False})
    r = client.put(f"{ADMIN}/{meal.id}", json=_payload(cat, marul, name="Yeşil Salata"))
    assert r.status_code == 200
    assert r.json()["is_available"] is False


@pytest.mark.parametrize("meal_id", ["9999", "99999999999"])
def test_olmayan_yemek_404(client, db, admin, data, meal_id):
    cat, marul, *_ = data
    assert (
        client.put(f"{ADMIN}/{meal_id}", json=_payload(cat, marul)).status_code == 404
    )
    for action in ("deactivate", "activate"):
        r = client.post(f"{ADMIN}/{meal_id}/{action}")
        assert r.status_code == 404
        assert r.json()["code"] == "NOT_FOUND"
    r = client.patch(f"{ADMIN}/{meal_id}/availability", json={"is_available": True})
    assert r.status_code == 404


# --- Pasife alma / aktifleştirme (BR-7) ------------------------------------------


def test_pasife_alma_ve_geri_acma(client, db, admin, data):
    cat, marul, *_ = data
    meal = _meal(db, cat, "Salata", [marul])
    r = client.post(f"{ADMIN}/{meal.id}/deactivate")
    assert r.status_code == 200
    assert r.json()["is_active"] is False
    assert client.get("/api/meals").json()["meals"] == []  # BR-3

    r = client.post(f"{ADMIN}/{meal.id}/activate")
    assert r.status_code == 200
    assert r.json()["is_active"] is True
    logs = _audits(db)
    assert [log.action.value for log in logs] == ["deactivate", "activate"]
    assert (logs[0].before["is_active"], logs[0].after["is_active"]) == (True, False)


def test_zaten_pasif_ya_da_aktifse_200_ve_denetim_yok(client, db, admin, data):
    cat, marul, *_ = data
    active = _meal(db, cat, "Salata", [marul])
    inactive = _meal(db, cat, "Eski", [marul], is_active=False)
    assert client.post(f"{ADMIN}/{active.id}/activate").status_code == 200
    assert client.post(f"{ADMIN}/{inactive.id}/deactivate").status_code == 200
    assert _audits(db) == []


def test_aktiflestirme_pasif_bagimlilikta_409_br7(client, db, admin, data):
    _, marul, *_ = data
    eski = _category(db, "Eski", is_active=False)
    pasif = _ingredient(db, "Pasif malzeme", is_active=False)
    meal = _meal(db, eski, "Salata", [marul, pasif], is_active=False)
    r = client.post(f"{ADMIN}/{meal.id}/activate")
    assert r.status_code == 409
    body = r.json()
    assert body["reason"] == "INACTIVE_DEPENDENCY"
    assert [(d["entity_type"], d["id"]) for d in body["details"]] == [
        ("category", eski.id),
        ("ingredient", pasif.id),
    ]
    assert db.get(Meal, meal.id).is_active is False
    assert _audits(db) == []


# --- Stok (availability) ---------------------------------------------------------


def test_stok_degisimi_ve_denetim(client, db, admin, data):
    cat, marul, *_ = data
    meal = _meal(db, cat, "Salata", [marul])
    r = client.patch(f"{ADMIN}/{meal.id}/availability", json={"is_available": False})
    assert r.status_code == 200
    assert r.json()["is_available"] is False
    [log] = _audits(db)
    assert log.action.value == "availability"
    assert (log.before["is_available"], log.after["is_available"]) == (True, False)

    # Aynı değer: 200, denetim kaydı yok
    r = client.patch(f"{ADMIN}/{meal.id}/availability", json={"is_available": False})
    assert r.status_code == 200
    assert len(_audits(db)) == 1


@pytest.mark.parametrize(
    ("payload", "field", "rule"),
    [
        ({}, "is_available", "missing"),
        ({"is_available": "belki"}, "is_available", "bool_parsing"),
        ({"is_available": True, "x": 1}, "x", "extra_forbidden"),
    ],
)
def test_stok_422(client, db, admin, data, payload, field, rule):
    cat, marul, *_ = data
    meal = _meal(db, cat, "Salata", [marul])
    r = client.patch(f"{ADMIN}/{meal.id}/availability", json=payload)
    assert r.status_code == 422
    assert {"field": field, "rule": rule} in r.json()["fields"]


# --- Yönetim listesi -------------------------------------------------------------


def test_liste_sira_status_ve_arama(client, db, admin, data):
    cat, marul, tavuk, _ = data
    tatli = _category(db, "Tatlılar", sort_order=0)
    salata = _meal(db, cat, "Izgara Tavuk Salata", [tavuk, marul])
    _meal(db, tatli, "Sütlaç", [marul])
    _meal(db, cat, "Eski Çorba", [marul], is_active=False)

    body = client.get(ADMIN).json()
    # Kategorinin sort_order'ı, sonra id; pasifler dahil
    assert [m["name"] for m in body] == ["Sütlaç", "Izgara Tavuk Salata", "Eski Çorba"]
    assert body[1]["id"] == salata.id
    assert [i["name"] for i in body[1]["ingredients"]] == [
        "Göbek marul",
        "Izgara tavuk",
    ]

    def names(query: str) -> list[str]:
        return [m["name"] for m in client.get(f"{ADMIN}?{query}").json()]

    assert names("status=active") == ["Sütlaç", "Izgara Tavuk Salata"]
    assert names("status=inactive") == ["Eski Çorba"]
    assert names("q=SALATA") == ["Izgara Tavuk Salata"]
    assert names("q=corba") == ["Eski Çorba"]  # normalize
    assert names("q=%25") == []  # LIKE joker karakteri kaçırılır
    assert names("q=corba&status=active") == []
    assert names("q=") == ["Sütlaç", "Izgara Tavuk Salata", "Eski Çorba"]


def test_liste_gecersiz_status_422(client, db, admin):
    r = client.get(f"{ADMIN}?status=silinmis")
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "status", "rule": "literal_error"}]
