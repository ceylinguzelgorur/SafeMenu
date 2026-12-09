"""Uygulama altyapısı: hata biçimi, güvenlik başlıkları, Origin, denetim kaydı."""

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.core.errors import (
    BusinessValidationError,
    ConflictError,
    install_error_handlers,
)
from app.core.headers import install_security_headers
from app.core.security import require_origin
from app.models import Admin, AuditAction, AuditLog, AuditSource, EntityType
from app.services import audit

ORIGIN = "http://localhost:8000"


class Body(BaseModel):
    name: str = Field(max_length=5)
    sort_order: int = Field(ge=0)


@pytest.fixture
def probe() -> TestClient:
    """Altyapıyı gerçek uç noktalardan bağımsız deneyen küçük uygulama."""
    app = FastAPI()
    install_error_handlers(app)
    install_security_headers(app)

    @app.post("/api/probe", dependencies=[Depends(require_origin)])
    def create(body: Body) -> dict[str, str]:
        return {"name": body.name}

    @app.get("/api/boom")
    def boom() -> None:
        raise RuntimeError("gizli ayrıntı")

    @app.get("/api/conflict")
    def conflict() -> None:
        raise ConflictError(
            "Kategori 1 aktif yemekte kullanılıyor.",
            reason="IN_USE",
            details=[
                {
                    "entity_type": "meal",
                    "id": 2,
                    "name": "Fırın Somon",
                    "is_active": True,
                }
            ],
        )

    return TestClient(app, raise_server_exceptions=False)


# --- Hata biçimi -----------------------------------------------------------------


def test_422_alan_ve_kural_doner_degeri_yansitmaz(probe):
    secret = "GIZLI-ALERJI-SECIMI"
    r = probe.post(
        "/api/probe",
        json={"name": secret, "sort_order": -1},
        headers={"Origin": ORIGIN},
    )
    assert r.status_code == 422
    body = r.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert {"field": "name", "rule": "string_too_long"} in body["fields"]
    assert {"field": "sort_order", "rule": "greater_than_equal"} in body["fields"]
    assert secret not in r.text
    assert "-1" not in r.text


def test_422_bozuk_json(probe):
    r = probe.post(
        "/api/probe",
        content=b"{bozuk",
        headers={"Origin": ORIGIN, "Content-Type": "application/json"},
    )
    assert r.status_code == 422
    assert r.json()["fields"][0]["rule"] == "json_invalid"
    assert "bozuk" not in r.text


def test_404_ve_405_bicimi(plain_client):
    r = plain_client.get("/api/yok")
    assert r.status_code == 404
    assert r.json() == {"code": "NOT_FOUND", "message": "Kayıt bulunamadı."}
    r = plain_client.post("/health")
    assert r.status_code == 405
    assert r.json()["code"] == "METHOD_NOT_ALLOWED"


def test_500_ayrinti_sizdirmaz(probe):
    r = probe.get("/api/boom")
    assert r.status_code == 500
    assert r.json() == {"code": "INTERNAL_ERROR", "message": "Beklenmeyen hata."}
    assert "gizli" not in r.text


def test_409_reason_ve_details(probe):
    r = probe.get("/api/conflict")
    assert r.status_code == 409
    body = r.json()
    assert body["code"] == "CONFLICT"
    assert body["reason"] == "IN_USE"
    assert body["details"] == [
        {"entity_type": "meal", "id": 2, "name": "Fırın Somon", "is_active": True}
    ]


def test_kapali_listeler_kodda_zorlanir():
    with pytest.raises(ValueError):
        ConflictError("x", reason="BASKA", details=[])
    with pytest.raises(ValueError):
        BusinessValidationError([{"field": "x", "rule": "uydurma_kural"}])
    BusinessValidationError([{"field": "allergens", "rule": "BR-4"}])
    BusinessValidationError([{"field": "category_id", "rule": "unknown_reference"}])


# --- Başlıklar ve Origin ---------------------------------------------------------


def test_health_ve_guvenlik_basliklari(plain_client):
    r = plain_client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True}
    assert r.headers["Cache-Control"] == "no-store"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Referrer-Policy"] == "no-referrer"
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]


@pytest.mark.parametrize("origin", [None, "http://kotu.example", "null"])
def test_origin_yoksa_ya_da_izinsizse_403(probe, origin):
    headers = {} if origin is None else {"Origin": origin}
    r = probe.post("/api/probe", json={"name": "a", "sort_order": 0}, headers=headers)
    assert r.status_code == 403
    assert r.json()["code"] == "FORBIDDEN_ORIGIN"


def test_izinli_origin_gecer(probe):
    r = probe.post(
        "/api/probe", json={"name": "a", "sort_order": 0}, headers={"Origin": ORIGIN}
    )
    assert r.status_code == 200


# --- Denetim kaydı (veritabanı gerekir) ----------------------------------------


def _admin(db) -> Admin:
    from app.core.config import get_settings

    admin = Admin(email=get_settings().admin_email.lower(), password_hash="x")
    db.add(admin)
    db.flush()
    return admin


def _count(db) -> int:
    return db.scalar(select(func.count()).select_from(AuditLog))


def test_audit_degisiklik_yoksa_yazmaz(db):
    admin = _admin(db)
    snap = {"name": "Tatlılar", "sort_order": 1, "is_active": True}
    result = audit.record(
        db,
        source=AuditSource.ADMIN,
        admin_id=admin.id,
        action=AuditAction.UPDATE,
        entity_type=EntityType.CATEGORY,
        entity_id=1,
        entity_name="Tatlılar",
        before=snap,
        after=dict(snap),
    )
    assert result is None
    assert _count(db) == 0


def test_audit_ayni_islemde_yazar_ve_geri_alinir(db):
    admin = _admin(db)
    db.commit()  # admin kalıcı (test savepoint'i içinde)
    audit.record(
        db,
        source=AuditSource.ADMIN,
        admin_id=admin.id,
        action=AuditAction.CREATE,
        entity_type=EntityType.CATEGORY,
        entity_id=1,
        entity_name="Tatlılar",
        before=None,
        after={"name": "Tatlılar"},
    )
    assert _count(db) == 1
    db.rollback()  # değişiklik geri alınırsa kayıt da kalmaz
    assert _count(db) == 0


def test_audit_admin_kaynakli_kayitta_admin_id_zorunlu(db):
    with pytest.raises(ValueError):
        audit.record(
            db,
            source=AuditSource.ADMIN,
            action=AuditAction.CREATE,
            entity_type=EntityType.CATEGORY,
            entity_id=1,
            entity_name="x",
            before=None,
            after={"name": "x"},
        )


# --- Ön yüz (statik dosyalar, D5) ------------------------------------------------


def test_on_yuz_ayni_adresten_ve_guvenlik_basliklariyla(plain_client):
    r = plain_client.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "script-src 'self'" in r.headers["Content-Security-Policy"]
    assert plain_client.get("/js/api.js").status_code == 200


def test_on_yuz_api_404_ve_405_bicimini_bozmaz(plain_client):
    for method, path in [
        ("get", "/yok.html"),
        ("post", "/api/yok"),
        ("get", "/../.env"),
    ]:
        r = getattr(plain_client, method)(path)
        assert r.status_code == 404
        assert r.json() == {"code": "NOT_FOUND", "message": "Kayıt bulunamadı."}
    assert plain_client.post("/health").status_code == 405
