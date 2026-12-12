"""Kategori referans dilimi (FR-2.11, BR-6, BR-13, KARARLAR §7.1-7.5)."""

from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import Admin, AuditLog, Category, Meal

ADMIN = "/api/admin/categories"


@pytest.fixture
def admin(client, make_admin, login_as) -> Admin:
    a = make_admin()
    login_as(client, a)
    return a


def _category(db, name: str, sort_order: int = 0, is_active: bool = True) -> Category:
    from app.services.normalization import normalize

    c = Category(
        name=name,
        normalized_name=normalize(name),
        sort_order=sort_order,
        is_active=is_active,
    )
    db.add(c)
    db.commit()
    return c


def _meal(db, category: Category, name: str, is_active: bool = True) -> Meal:
    from app.services.normalization import normalize

    m = Meal(
        name=name,
        normalized_name=normalize(name),
        price=Decimal("100.00"),
        category_id=category.id,
        is_active=is_active,
    )
    db.add(m)
    db.commit()
    return m


def _audits(db) -> list[AuditLog]:
    return list(db.scalars(select(AuditLog).order_by(AuditLog.id)))


# --- Herkese açık ----------------------------------------------------------------


def test_public_yalnizca_aktifler_sirali_ve_musteri_alanlari(client, db):
    _category(db, "Tatlılar", sort_order=2)
    _category(db, "Ana yemekler", sort_order=1)
    _category(db, "Eski", sort_order=0, is_active=False)
    r = client.get("/api/categories")
    assert r.status_code == 200
    assert r.headers["Cache-Control"] == "no-store"
    body = r.json()
    assert [c["name"] for c in body] == ["Ana yemekler", "Tatlılar"]
    assert set(body[0]) == {"id", "name", "sort_order"}  # yönetim alanı sızmaz


def test_public_cerez_ya_da_admin_istemez(client, db):
    _category(db, "Ana yemekler")
    assert client.get("/api/categories", headers={"Origin": ""}).status_code == 200


# --- Oluşturma -------------------------------------------------------------------


def test_olusturma_201_normalize_ve_denetim(client, db, admin):
    r = client.post(ADMIN, json={"name": "  Tatlılar  ", "sort_order": 3})
    assert r.status_code == 201
    body = r.json()
    assert body == {
        "id": body["id"],
        "name": "Tatlılar",
        "sort_order": 3,
        "is_active": True,
        "active_meal_count": 0,
    }
    assert db.get(Category, body["id"]).normalized_name == "tatlilar"
    [log] = _audits(db)
    assert (log.action.value, log.entity_type.value, log.source.value) == (
        "create",
        "category",
        "admin",
    )
    assert log.admin_id == admin.id
    assert log.before is None
    # §7.3: yalnızca saklanan alanlar (+ id); hesaplanmış active_meal_count yok.
    assert log.after == {k: v for k, v in body.items() if k != "active_meal_count"}


def test_ayni_normalize_ad_409_name_exists(client, db, admin):
    existing = _category(db, "Tatlılar")
    r = client.post(ADMIN, json={"name": "TATLILAR"})
    assert r.status_code == 409
    body = r.json()
    assert body["reason"] == "NAME_EXISTS"
    assert body["details"] == [
        {
            "entity_type": "category",
            "id": existing.id,
            "name": "Tatlılar",
            "is_active": True,
        }
    ]
    assert _audits(db) == []


def test_pasif_kayit_varsa_geri_acma_onerisi(client, db, admin):
    _category(db, "Çorbalar", is_active=False)
    r = client.post(ADMIN, json={"name": "corbalar"})
    assert r.status_code == 409
    assert r.json()["details"][0]["is_active"] is False
    assert "pasif" in r.json()["message"]


@pytest.mark.parametrize(
    ("payload", "field", "rule"),
    [
        ({"name": "   "}, "name", "string_too_short"),
        ({"name": "x" * 61}, "name", "string_too_long"),
        ({"name": "Tatlılar", "sort_order": -1}, "sort_order", "greater_than_equal"),
        ({"name": "Tatlılar", "sort_order": 10000}, "sort_order", "less_than_equal"),
        ({"sort_order": 1}, "name", "missing"),
        ({"name": "Tatlılar", "renk": "kırmızı"}, "renk", "extra_forbidden"),
    ],
)
def test_olusturma_422(client, db, admin, payload, field, rule):
    r = client.post(ADMIN, json=payload)
    assert r.status_code == 422
    assert {"field": field, "rule": rule} in r.json()["fields"]
    assert _audits(db) == []


@pytest.mark.parametrize("sort_order", [0, 9999])
def test_sira_sinirlari_kabul_edilir(client, db, admin, sort_order):
    """KARARLAR §7 alan sınırları: sort_order 0 ile 9999 arası (uçlar dahil)."""
    r = client.post(ADMIN, json={"name": "Tatlılar", "sort_order": sort_order})
    assert r.status_code == 201
    assert r.json()["sort_order"] == sort_order


def test_origin_yoksa_403_ve_kayit_yok(client, db, admin):
    r = client.post(ADMIN, json={"name": "Tatlılar"}, headers={"Origin": ""})
    assert r.status_code == 403
    assert db.scalar(select(Category)) is None


def test_oturum_yoksa_401(client, db):
    r = client.get(ADMIN)
    assert r.status_code == 401
    assert r.json()["code"] == "UNAUTHENTICATED"


# --- Güncelleme ------------------------------------------------------------------


def test_guncelleme_ve_denetim(client, db, admin):
    c = _category(db, "Tatlılar", sort_order=1)
    r = client.put(
        f"{ADMIN}/{c.id}", json={"name": "Tatlı ve İçecekler", "sort_order": 5}
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Tatlı ve İçecekler"
    assert db.get(Category, c.id).normalized_name == "tatli ve icecekler"
    [log] = _audits(db)
    assert log.action.value == "update"
    assert log.before["name"] == "Tatlılar"
    assert log.after["sort_order"] == 5


def test_degisiklik_yoksa_200_ve_denetim_yok(client, db, admin):
    c = _category(db, "Tatlılar", sort_order=1)
    r = client.put(f"{ADMIN}/{c.id}", json={"name": " Tatlılar ", "sort_order": 1})
    assert r.status_code == 200
    assert _audits(db) == []


def test_baska_kategorinin_adina_guncelleme_409(client, db, admin):
    _category(db, "Tatlılar")
    c = _category(db, "Çorbalar")
    r = client.put(f"{ADMIN}/{c.id}", json={"name": "tatlilar"})
    assert r.status_code == 409
    assert r.json()["reason"] == "NAME_EXISTS"


def test_yalnizca_yazim_duzeltmesi_kendi_adiyla_cakismaz(client, db, admin):
    c = _category(db, "Tatlilar")
    r = client.put(f"{ADMIN}/{c.id}", json={"name": "Tatlılar"})
    assert r.status_code == 200
    assert r.json()["name"] == "Tatlılar"


def test_olmayan_kategori_404(client, db, admin):
    r = client.put(f"{ADMIN}/9999", json={"name": "x"})
    assert r.status_code == 404
    assert r.json()["code"] == "NOT_FOUND"


# --- Pasife alma / aktifleştirme -------------------------------------------------


def test_aktif_yemegi_olan_kategori_pasife_alinamaz(client, db, admin):
    c = _category(db, "Ana yemekler")
    meal = _meal(db, c, "Fırın Somon")
    _meal(db, c, "Eski Yemek", is_active=False)
    r = client.post(f"{ADMIN}/{c.id}/deactivate")
    assert r.status_code == 409
    body = r.json()
    assert body["reason"] == "IN_USE"
    assert body["details"] == [
        {"entity_type": "meal", "id": meal.id, "name": "Fırın Somon", "is_active": True}
    ]
    assert db.get(Category, c.id).is_active is True
    assert _audits(db) == []


def test_pasife_alma_ve_geri_acma(client, db, admin):
    c = _category(db, "Tatlılar")
    _meal(db, c, "Eski Yemek", is_active=False)  # pasif yemek engel değildir
    r = client.post(f"{ADMIN}/{c.id}/deactivate")
    assert r.status_code == 200
    assert r.json()["is_active"] is False
    assert client.get("/api/categories").json() == []

    r = client.post(f"{ADMIN}/{c.id}/activate")
    assert r.status_code == 200
    assert r.json()["is_active"] is True
    logs = _audits(db)
    assert [log.action.value for log in logs] == ["deactivate", "activate"]
    assert logs[0].before == {
        "id": c.id,
        "name": "Tatlılar",
        "sort_order": 0,
        "is_active": True,
    }
    assert logs[0].after == {**logs[0].before, "is_active": False}


def test_denetim_anlik_goruntusu_seed_ile_ayni_bicimde(client, db, admin):
    """§7.3: kategori anlık görüntüsü seed'dekiyle aynı anahtarları taşır."""
    from app.seed import _category_snapshot

    c = _category(db, "Tatlılar", sort_order=2)
    _meal(db, c, "Sütlaç")  # active_meal_count = 1 olsa da kayda girmez
    r = client.put(f"{ADMIN}/{c.id}", json={"name": "Tatlılar", "sort_order": 4})
    assert r.status_code == 200
    assert r.json()["active_meal_count"] == 1
    [log] = _audits(db)
    db.refresh(c)
    assert log.after == _category_snapshot(c)
    assert (
        set(log.before) == set(log.after) == {"id", "name", "sort_order", "is_active"}
    )


def test_zaten_pasif_ya_da_aktifse_200_ve_denetim_yok(client, db, admin):
    active = _category(db, "Tatlılar")
    inactive = _category(db, "Eski", is_active=False)
    assert client.post(f"{ADMIN}/{active.id}/activate").status_code == 200
    assert client.post(f"{ADMIN}/{inactive.id}/deactivate").status_code == 200
    assert _audits(db) == []


# --- Yönetim listesi -------------------------------------------------------------


def test_yonetim_listesi_status_ve_aktif_yemek_sayisi(client, db, admin):
    a = _category(db, "Ana yemekler", sort_order=1)
    _category(db, "Eski", sort_order=2, is_active=False)
    _meal(db, a, "Fırın Somon")
    _meal(db, a, "Izgara Tavuk")
    _meal(db, a, "Pasif Yemek", is_active=False)

    all_ = client.get(ADMIN).json()
    assert [(c["name"], c["active_meal_count"]) for c in all_] == [
        ("Ana yemekler", 2),
        ("Eski", 0),
    ]
    assert [c["name"] for c in client.get(f"{ADMIN}?status=active").json()] == [
        "Ana yemekler"
    ]
    assert [c["name"] for c in client.get(f"{ADMIN}?status=inactive").json()] == [
        "Eski"
    ]

    r = client.get(f"{ADMIN}?status=silinmis")
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "status", "rule": "literal_error"}]
    assert "silinmis" not in r.text
