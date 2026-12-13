"""Denetim kayıtlarını listeleme: GET /api/admin/audit-logs (FR-2.14, KARARLAR §7.4)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.models import Admin, AuditAction, AuditLog, AuditSource, EntityType

URL = "/api/admin/audit-logs"


@pytest.fixture
def admin(client, make_admin, login_as) -> Admin:
    a = make_admin()
    login_as(client, a)
    return a


def _log(
    db,
    name: str,
    *,
    at: datetime,
    entity_type: EntityType = EntityType.INGREDIENT,
    action: AuditAction = AuditAction.UPDATE,
    admin: Admin | None = None,
    entity_id: int = 1,
) -> AuditLog:
    log = AuditLog(
        admin_id=admin.id if admin else None,
        source=AuditSource.ADMIN if admin else AuditSource.SEED,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        entity_name=name,
        before=None
        if action is AuditAction.CREATE
        else {"id": entity_id, "name": name},
        after={"id": entity_id, "name": name},
        created_at=at,
    )
    db.add(log)
    db.commit()
    return log


T0 = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)


def _names(r) -> list[str]:
    return [row["entity_name"] for row in r.json()]


def test_bos_liste(client, db, admin):
    r = client.get(URL)
    assert r.status_code == 200
    assert r.json() == []


def test_yeniden_eskiye_ve_alanlar(client, db, admin):
    _log(
        db, "Gluten", at=T0, entity_type=EntityType.ALLERGEN, action=AuditAction.CREATE
    )
    newer = _log(db, "Tereyağı", at=T0 + timedelta(hours=1), admin=admin, entity_id=12)
    newer.affected_meal_ids = [3, 8]
    db.commit()

    r = client.get(URL)
    assert r.status_code == 200
    first, second = r.json()
    assert first == {
        "id": newer.id,
        "created_at": "2026-12-12T10:00:00Z",
        "source": "admin",
        "admin_email": admin.email,
        "action": "update",
        "entity_type": "ingredient",
        "entity_id": 12,
        "entity_name": "Tereyağı",
        "before": {"id": 12, "name": "Tereyağı"},
        "after": {"id": 12, "name": "Tereyağı"},
        "affected_meal_ids": [3, 8],
    }
    # seed kaydı: admin_email null, create'te before null
    assert second["source"] == "seed"
    assert second["admin_email"] is None
    assert second["action"] == "create"
    assert second["before"] is None
    assert second["affected_meal_ids"] is None


def test_ayni_anda_olusanlar_id_sirasiyla(client, db, admin):
    a = _log(db, "A", at=T0)
    b = _log(db, "B", at=T0)
    assert [row["id"] for row in client.get(URL).json()] == [b.id, a.id]


def test_en_cok_100_kayit_en_yeniler(client, db, admin):
    for i in range(105):
        _log(db, f"Kayıt {i}", at=T0 + timedelta(minutes=i))
    r = client.get(URL)
    names = _names(r)
    assert len(names) == 100
    assert names[0] == "Kayıt 104"
    assert names[-1] == "Kayıt 5"


def test_entity_type_suzgeci(client, db, admin):
    _log(db, "Süt", at=T0, entity_type=EntityType.ALLERGEN)
    _log(db, "Tereyağı", at=T0, entity_type=EntityType.INGREDIENT)
    _log(db, "Tatlılar", at=T0, entity_type=EntityType.CATEGORY)
    r = client.get(URL, params={"entity_type": "allergen"})
    assert _names(r) == ["Süt"]


def test_gecersiz_entity_type_422(client, db, admin):
    r = client.get(URL, params={"entity_type": "admin"})
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "entity_type", "rule": "enum"}]


@pytest.mark.parametrize(
    "q", ["seker icecegi", "ŞEKER", "  içeceğİ  ", "Seker\tIcecegi"]
)
def test_q_normalize_edilmis_alt_metin(client, db, admin, q):
    _log(db, "Şeker İçeceği", at=T0)
    _log(db, "Tuz", at=T0)
    assert _names(client.get(URL, params={"q": q})) == ["Şeker İçeceği"]


def test_q_ozel_karakterler_joker_degil(client, db, admin):
    _log(db, "Tuz", at=T0)
    _log(db, "Yüzde %50 kakao", at=T0)
    assert _names(client.get(URL, params={"q": "%"})) == ["Yüzde %50 kakao"]
    assert _names(client.get(URL, params={"q": "_"})) == []


def test_bos_q_suzgec_degil(client, db, admin):
    _log(db, "Tuz", at=T0)
    assert _names(client.get(URL, params={"q": "   "})) == ["Tuz"]


def test_tarih_istanbul_gunune_gore(client, db, admin):
    """İstanbul UTC+3: 10.12 20:59 UTC = 10.12 23:59 yerel; 21:00 UTC = 11.12 00:00 yerel."""
    _log(db, "Gece yarısından önce", at=datetime(2026, 12, 10, 20, 59, tzinfo=UTC))
    _log(db, "Gece yarısı", at=datetime(2026, 12, 10, 21, 0, tzinfo=UTC))
    _log(db, "Gün sonu", at=datetime(2026, 12, 11, 20, 59, 59, tzinfo=UTC))
    _log(db, "Ertesi gün", at=datetime(2026, 12, 11, 21, 0, tzinfo=UTC))

    day = {"from": "2026-12-11", "to": "2026-12-11"}
    assert _names(client.get(URL, params=day)) == ["Gün sonu", "Gece yarısı"]
    assert _names(client.get(URL, params={"to": "2026-12-10"})) == [
        "Gece yarısından önce"
    ]
    assert _names(client.get(URL, params={"from": "2026-12-12"})) == ["Ertesi gün"]


def test_from_to_dan_buyukse_422_invalid_range(client, db, admin):
    r = client.get(URL, params={"from": "2026-12-12", "to": "2026-12-11"})
    assert r.status_code == 422
    assert r.json()["fields"] == [{"field": "to", "rule": "invalid_range"}]


@pytest.mark.parametrize("bad", ["2026-13-01", "12.12.2026", "dün"])
def test_gecersiz_tarih_422(client, db, admin, bad):
    r = client.get(URL, params={"from": bad})
    assert r.status_code == 422
    (field,) = r.json()["fields"]
    assert field["field"] == "from"
    assert field["rule"].startswith("date_")
    assert bad not in r.text  # gönderilen değer yanıta girmez


def test_filtreler_birlikte(client, db, admin):
    _log(db, "Tereyağı", at=T0, entity_type=EntityType.INGREDIENT)
    _log(db, "Tereyağı", at=T0 - timedelta(days=5), entity_type=EntityType.INGREDIENT)
    _log(db, "Tereyağlı kek", at=T0, entity_type=EntityType.MEAL)
    r = client.get(
        URL,
        params={"entity_type": "ingredient", "q": "tereyag", "from": "2026-12-12"},
    )
    assert len(r.json()) == 1


def test_listeleme_kayit_yazmaz(client, db, admin):
    _log(db, "Tuz", at=T0)
    client.get(URL)
    assert db.scalar(select(func.count()).select_from(AuditLog)) == 1


def test_gercek_islem_listede_gorunur(client, db, admin):
    """Kategori API'siyle yapılan değişiklik denetim listesinde admin e-postasıyla görünür."""
    created = client.post(
        "/api/admin/categories", json={"name": "Tatlılar", "sort_order": 3}
    )
    assert created.status_code == 201
    (row,) = client.get(URL).json()
    assert row["entity_type"] == "category"
    assert row["entity_id"] == created.json()["id"]
    assert row["action"] == "create"
    assert row["admin_email"] == admin.email
    assert row["after"]["name"] == "Tatlılar"


def test_get_origin_istemez(client, db, admin):
    assert client.get(URL, headers={"Origin": ""}).status_code == 200


def test_oturum_yoksa_401(client, db):
    r = client.get(URL)
    assert r.status_code == 401
    assert r.json()["code"] == "UNAUTHENTICATED"


def test_yazma_yolu_yok(client, db, admin):
    _log(db, "Tuz", at=T0)
    assert client.post(URL, json={}).status_code == 405
