"""Alerjen yönetimi (BR-6, BR-13, BR-17, KARARLAR §7.1-7.4)."""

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

ADMIN = "/api/admin/allergens"
OFFICIAL = "Süt ve süt ürünleri (laktoz dahil)"


@pytest.fixture
def admin(client, make_admin, login_as) -> Admin:
    a = make_admin()
    login_as(client, a)
    return a


def _allergen(
    db,
    name: str,
    *,
    regulated: bool = False,
    is_active: bool = True,
    official_name: str | None = None,
    aliases: list[str] | None = None,
) -> Allergen:
    a = Allergen(
        name=name,
        normalized_name=normalize(name),
        official_name=official_name,
        aliases=aliases or [],
        is_regulated=regulated,
        is_active=is_active,
    )
    db.add(a)
    db.commit()
    return a


def _ingredient(
    db, name: str, allergen: Allergen, is_active: bool = True
) -> Ingredient:
    i = Ingredient(
        name=name,
        normalized_name=normalize(name),
        is_active=is_active,
        allergen_links=[
            IngredientAllergen(allergen_id=allergen.id, risk_level=RiskLevel.CONTAINS)
        ],
    )
    db.add(i)
    db.commit()
    return i


def _audits(db) -> list[AuditLog]:
    return list(db.scalars(select(AuditLog).order_by(AuditLog.id)))


@pytest.fixture
def sut(db) -> Allergen:
    """Yönetmelik alerjeni."""
    return _allergen(
        db, "Süt", regulated=True, official_name=OFFICIAL, aliases=["laktoz", "kazein"]
    )


# --- Yetki ve Origin -------------------------------------------------------------


def test_cerezsiz_401(client):
    assert client.get(ADMIN).status_code == 401


def test_originsiz_yazma_403(client, admin):
    r = client.post(ADMIN, json={"name": "Kivi"}, headers={"Origin": ""})
    assert r.status_code == 403


# --- Liste -----------------------------------------------------------------------


def test_liste_pasifler_dahil_id_sirasi(client, db, admin, sut):
    kivi = _allergen(db, "Kivi", is_active=False)
    r = client.get(ADMIN)
    assert r.status_code == 200
    assert r.json() == [
        {
            "id": sut.id,
            "name": "Süt",
            "official_name": OFFICIAL,
            "aliases": ["laktoz", "kazein"],
            "is_regulated": True,
            "is_active": True,
        },
        {
            "id": kivi.id,
            "name": "Kivi",
            "official_name": None,
            "aliases": [],
            "is_regulated": False,
            "is_active": False,
        },
    ]


# --- Oluşturma -------------------------------------------------------------------


def test_olusturma_201_ek_alerjen_ve_denetim(client, db, admin):
    r = client.post(
        ADMIN, json={"name": "  Kivi ", "aliases": ["kivi meyvesi", " aktinidin "]}
    )
    assert r.status_code == 201
    body = r.json()
    assert body == {
        "id": body["id"],
        "name": "Kivi",
        "official_name": None,
        "aliases": ["kivi meyvesi", "aktinidin"],
        "is_regulated": False,
        "is_active": True,
    }
    [log] = _audits(db)
    assert (log.action.value, log.entity_type.value, log.source.value) == (
        "create",
        "allergen",
        "admin",
    )
    assert log.admin_id == admin.id and log.before is None
    # §7.3: name, official_name, aliases, is_active (+ id); is_regulated girmez.
    assert log.after == {
        "id": body["id"],
        "name": "Kivi",
        "official_name": None,
        "aliases": ["kivi meyvesi", "aktinidin"],
        "is_active": True,
    }


def test_yeni_alerjen_public_aramada_bulunur(client, db, admin):
    client.post(ADMIN, json={"name": "Kivi", "aliases": ["aktinidin"]})
    r = client.post("/api/allergens/search", json={"query": "aktinidin"})
    assert [m["name"] for m in r.json()["matches"]] == ["Kivi"]


def test_ayni_ad_409_name_exists_pasif_dahil(client, db, admin):
    eski = _allergen(db, "Kivi", is_active=False)
    r = client.post(ADMIN, json={"name": "KİVİ"})
    assert r.status_code == 409
    body = r.json()
    assert body["reason"] == "NAME_EXISTS"
    assert body["message"] == "Bu adla pasif bir alerjen var. Geri açılsın mı?"
    assert body["details"] == [
        {"entity_type": "allergen", "id": eski.id, "name": "Kivi", "is_active": False}
    ]


@pytest.mark.parametrize(
    "body,field,rule",
    [
        ({"name": ""}, "name", "string_too_short"),
        ({"name": "x" * 61}, "name", "string_too_long"),
        (
            {"name": "Kivi", "official_name": "x" * 301},
            "official_name",
            "string_too_long",
        ),
        (
            {"name": "Kivi", "aliases": [f"a{i}" for i in range(31)]},
            "aliases",
            "too_long",
        ),
        ({"name": "Kivi", "aliases": ["Peynir", "peynir "]}, "aliases", "duplicate"),
        ({"name": "Kivi", "is_regulated": True}, "is_regulated", "extra_forbidden"),
    ],
)
def test_sema_422(client, db, admin, body, field, rule):
    r = client.post(ADMIN, json=body)
    assert r.status_code == 422
    assert {"field": field, "rule": rule} in r.json()["fields"]
    assert "input" not in r.text
    assert db.scalar(select(Allergen)) is None


@pytest.mark.parametrize(
    "aliases,rule", [(["x" * 41], "string_too_long"), ([" "], "string_too_short")]
)
def test_es_anlamli_ogesi_alan_adi_kararlar_bicimi(client, admin, aliases, rule):
    r = client.post(ADMIN, json={"name": "Kivi", "aliases": aliases})
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "aliases[0]", "rule": rule}]


# --- Güncelleme ------------------------------------------------------------------


def test_yonetmelik_alerjeninde_es_anlamli_duzenlenir(client, db, admin, sut):
    r = client.put(
        f"{ADMIN}/{sut.id}",
        json={
            "name": "Süt",
            "official_name": OFFICIAL,
            "aliases": ["laktoz", "peynir"],
        },
    )
    assert r.status_code == 200
    assert r.json()["aliases"] == ["laktoz", "peynir"]
    [log] = _audits(db)
    assert log.action.value == "update"
    assert (log.before["aliases"], log.after["aliases"]) == (
        ["laktoz", "kazein"],
        ["laktoz", "peynir"],
    )


@pytest.mark.parametrize(
    "change",
    [
        {"name": "Süt ürünleri"},
        {"name": "süt"},  # büyük/küçük harf farkı da ad değişikliğidir
        {"official_name": None},
        {"official_name": "Başka resmî ad"},
    ],
)
def test_yonetmelik_alerjeninin_adi_degismez_409_regulated(
    client, db, admin, sut, change
):
    body = {"name": "Süt", "official_name": OFFICIAL, "aliases": ["laktoz"]} | change
    r = client.put(f"{ADMIN}/{sut.id}", json=body)
    assert r.status_code == 409
    assert r.json()["reason"] == "REGULATED"
    assert r.json()["details"] == []
    db.refresh(sut)
    assert (sut.name, sut.aliases) == ("Süt", ["laktoz", "kazein"])
    assert _audits(db) == []


@pytest.mark.parametrize("blank", ["", "   "])
def test_bos_resmi_ad_null_sayilir(client, db, admin, blank):
    """KARARLAR v0.8 §7.1: isteğe bağlı metin boşsa null saklanır ve döner."""
    r = client.post(ADMIN, json={"name": "Kivi", "official_name": blank, "aliases": []})
    assert r.status_code == 201
    assert r.json()["official_name"] is None
    assert db.get(Allergen, r.json()["id"]).official_name is None
    assert _audits(db)[-1].after["official_name"] is None


def test_bos_resmi_ad_degisiklik_sayilmaz(client, db, admin):
    kivi = _allergen(db, "Kivi")
    r = client.put(
        f"{ADMIN}/{kivi.id}", json={"name": "Kivi", "official_name": " ", "aliases": []}
    )
    assert r.status_code == 200
    assert _audits(db) == []


def test_yonetmelik_alerjeninde_bos_resmi_ad_409_regulated(client, db, admin, sut):
    """Boş resmî ad null'dır; yönetmelik alerjeninde resmî adı silmek değişikliktir."""
    r = client.put(
        f"{ADMIN}/{sut.id}",
        json={"name": "Süt", "official_name": "  ", "aliases": ["laktoz"]},
    )
    assert r.status_code == 409
    assert r.json()["reason"] == "REGULATED"


def test_ek_alerjenin_adi_degisir(client, db, admin):
    kivi = _allergen(db, "Kivi")
    r = client.put(f"{ADMIN}/{kivi.id}", json={"name": "Kivi meyvesi", "aliases": []})
    assert r.status_code == 200
    assert db.get(Allergen, kivi.id).normalized_name == "kivi meyvesi"


def test_guncellemede_baska_kaydin_adi_409(client, db, admin, sut):
    kivi = _allergen(db, "Kivi")
    r = client.put(f"{ADMIN}/{kivi.id}", json={"name": "SÜT", "aliases": []})
    assert r.status_code == 409
    assert r.json()["reason"] == "NAME_EXISTS"


def test_degisiklik_yoksa_200_ve_kayit_yok(client, db, admin, sut):
    r = client.put(
        f"{ADMIN}/{sut.id}",
        json={
            "name": "Süt",
            "official_name": OFFICIAL,
            "aliases": ["laktoz", "kazein"],
        },
    )
    assert r.status_code == 200
    assert _audits(db) == []


@pytest.mark.parametrize("bad_id", [999, 2_147_483_648])
def test_olmayan_id_404(client, admin, bad_id):
    assert client.put(f"{ADMIN}/{bad_id}", json={"name": "Kivi"}).status_code == 404
    assert client.post(f"{ADMIN}/{bad_id}/deactivate").status_code == 404


# --- Pasife alma / aktifleştirme -------------------------------------------------


def test_yonetmelik_alerjeni_pasife_alinamaz_409_regulated(client, db, admin, sut):
    r = client.post(f"{ADMIN}/{sut.id}/deactivate")
    assert r.status_code == 409
    assert (r.json()["reason"], r.json()["details"]) == ("REGULATED", [])
    assert db.get(Allergen, sut.id).is_active is True


def test_yonetmelik_alerjeni_aktiflestirme_etkisiz(client, db, admin, sut):
    r = client.post(f"{ADMIN}/{sut.id}/activate")
    assert r.status_code == 200 and r.json()["is_active"] is True
    assert _audits(db) == []


def test_aktif_malzemede_kullanilan_pasife_alinamaz_409_in_use(client, db, admin):
    kivi = _allergen(db, "Kivi")
    salata = _ingredient(db, "Meyve salatası", kivi)
    _ingredient(db, "Eski tatlı", kivi, is_active=False)
    r = client.post(f"{ADMIN}/{kivi.id}/deactivate")
    assert r.status_code == 409
    body = r.json()
    assert body["reason"] == "IN_USE"
    assert body["message"] == "Bu alerjen 1 aktif malzemede kullanılıyor."
    assert body["details"] == [
        {
            "entity_type": "ingredient",
            "id": salata.id,
            "name": "Meyve salatası",
            "is_active": True,
        }
    ]
    assert db.get(Allergen, kivi.id).is_active is True


def test_pasife_alma_ve_aktiflestirme_denetim(client, db, admin):
    kivi = _allergen(db, "Kivi")
    _ingredient(db, "Eski tatlı", kivi, is_active=False)  # pasif malzeme engel değil
    r = client.post(f"{ADMIN}/{kivi.id}/deactivate")
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert client.post(f"{ADMIN}/{kivi.id}/deactivate").status_code == 200  # etkisiz
    # Pasif alerjen müşteri listesinde görünmez.
    assert "Kivi" not in [a["name"] for a in client.get("/api/allergens").json()]
    r = client.post(f"{ADMIN}/{kivi.id}/activate")
    assert r.status_code == 200 and r.json()["is_active"] is True
    logs = _audits(db)
    assert [log.action.value for log in logs] == ["deactivate", "activate"]
    assert logs[0].after == {**logs[0].before, "is_active": False}


def test_denetim_anlik_goruntusu_seed_ile_ayni_bicimde(client, db, admin, sut):
    """§7.3: alerjen anlık görüntüsü seed'deki _allergen_snapshot ile aynı biçimde."""
    from app.seed import _allergen_snapshot

    r = client.put(
        f"{ADMIN}/{sut.id}",
        json={"name": "Süt", "official_name": OFFICIAL, "aliases": ["peynir"]},
    )
    assert r.status_code == 200
    [log] = _audits(db)
    db.refresh(sut)
    assert log.after == _allergen_snapshot(sut)
    assert set(log.after) == {"id", "name", "official_name", "aliases", "is_active"}
