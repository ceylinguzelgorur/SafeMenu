"""Giriş, çıkış, me, hız sınırı ve oturum çerezi (FR-2.1, FR-2.2, NFR-S1, S3-S5, S8).

TC-AUTH-001..007 için otomatik karşılıklar.
"""

import logging
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from app.core.security import JWT_ALGORITHM, SESSION_COOKIE

LOGIN = "/api/auth/login"
LOGOUT = "/api/auth/logout"
ME = "/api/auth/me"
FAILED = "E-posta veya şifre hatalı."


def _email() -> str:
    return get_settings().admin_email.lower()


# conftest.py'deki test şifresi; fixture yerine sabit, çünkü parametrelerde de kullanılıyor.
TEST_ADMIN_PASSWORD = "test-sifresi-12+"


def _login(client, email=None, password=TEST_ADMIN_PASSWORD, **kw):
    return client.post(
        LOGIN, json={"email": email or _email(), "password": password}, **kw
    )


def _set_cookie(r) -> str:
    return r.headers["set-cookie"]


def _token(sub: str, **delta) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": sub,
        "iat": now,
        "exp": now + timedelta(**(delta or {"hours": 1})),
    }
    return jwt.encode(payload, get_settings().secret_key, algorithm=JWT_ALGORITHM)


# --- Giriş -----------------------------------------------------------------------


def test_dogru_giris_200_ve_cerez(client, make_admin):
    make_admin()
    r = _login(client)
    assert r.status_code == 200
    assert r.json() == {"email": _email()}
    cookie = _set_cookie(r)
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    lowered = cookie.lower()
    assert "httponly" in lowered
    assert "samesite=strict" in lowered
    assert "path=/" in lowered
    assert f"max-age={get_settings().session_hours * 3600}" in lowered
    assert ("secure" in lowered.replace("samesite", "")) is get_settings().cookie_secure


def test_eposta_buyuk_kucuk_harf_ve_bosluk_onemsiz(client, make_admin):
    make_admin()
    assert _login(client, email=f"  {_email().upper()} ").status_code == 200


@pytest.mark.parametrize(
    ("email", "password"),
    [
        (None, "yanlis-sifre-123"),  # şifre yanlış
        ("yok@safemenu.tr", TEST_ADMIN_PASSWORD),  # kayıt yok
        ("bicimsiz-eposta", TEST_ADMIN_PASSWORD),  # biçimsiz e-posta da 401
        (None, "ş" * 40),  # bcrypt sınırını (72 bayt) aşan şifre
    ],
)
def test_her_kimlik_sorunu_ayni_401(client, make_admin, email, password):
    make_admin()
    r = _login(client, email=email, password=password)
    assert r.status_code == 401
    assert r.json() == {"code": "UNAUTHENTICATED", "message": FAILED}
    assert "set-cookie" not in r.headers


def test_pasif_admin_giremez(client, make_admin):
    make_admin(is_active=False)
    r = _login(client)
    assert r.status_code == 401
    assert r.json()["message"] == FAILED


@pytest.mark.parametrize(
    ("body", "field", "rule"),
    [
        ({"email": "", "password": "x"}, "email", "string_too_short"),
        ({"email": "a@b.c", "password": ""}, "password", "string_too_short"),
        ({"email": "a@b.c"}, "password", "missing"),
    ],
)
def test_bos_ya_da_eksik_alan_422_degeri_yansitmaz(client, body, field, rule):
    r = client.post(LOGIN, json=body)
    assert r.status_code == 422
    assert {"field": field, "rule": rule} in r.json()["fields"]
    assert "a@b.c" not in r.text


def test_json_olmayan_govde_kabul_edilmez(client, make_admin):
    make_admin()
    r = client.post(
        LOGIN,
        content=f"email={_email()}&password={TEST_ADMIN_PASSWORD}",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert r.status_code == 422
    assert "set-cookie" not in r.headers


@pytest.mark.parametrize("path", [LOGIN, LOGOUT])
@pytest.mark.parametrize("origin", ["", "http://kotu.example"])
def test_giris_ve_cikis_origin_ister(client, make_admin, path, origin):
    make_admin()
    r = client.post(
        path,
        json={"email": _email(), "password": TEST_ADMIN_PASSWORD},
        headers={"Origin": origin},
    )
    assert r.status_code == 403
    assert r.json()["code"] == "FORBIDDEN_ORIGIN"
    assert "set-cookie" not in r.headers


def test_basarisiz_giris_loglanir_govde_loglanmaz(client, make_admin, caplog):
    make_admin()
    with caplog.at_level(logging.WARNING, logger="safemenu"):
        _login(client, password="gizli-yanlis-sifre")
    text = caplog.text
    assert "Başarısız giriş" in text
    assert "gizli-yanlis-sifre" not in text
    assert _email() not in text


# --- Hız sınırı (hesap kilidi yok) ----------------------------------------------


def test_hiz_siniri_429_ve_hesap_kilitlenmez(client, make_admin):
    make_admin()
    for _ in range(5):
        assert _login(client, password="yanlis-sifre-123").status_code == 401
    r = _login(client)  # doğru şifre de beklemek zorunda
    assert r.status_code == 429
    assert r.json() == {
        "code": "TOO_MANY_REQUESTS",
        "message": "Çok fazla deneme. Lütfen biraz sonra tekrar deneyin.",
    }
    assert "set-cookie" not in r.headers
    assert 1 <= int(r.headers["retry-after"]) <= 60  # KARARLAR §7: saniye


def test_hiz_siniri_yalnizca_giriste(client, make_admin, login_as):
    login_as(client, make_admin())
    for _ in range(10):
        assert client.get(ME).status_code == 200
    assert client.get("/api/categories").status_code == 200


# --- Oturum: me ve yönetim uç noktaları -----------------------------------------


def test_giris_me_yonetim_cikis_akisi(client, make_admin):
    make_admin()
    assert _login(client).status_code == 200
    assert client.get(ME).json() == {"email": _email()}
    assert client.get("/api/admin/categories").status_code == 200

    r = client.post(LOGOUT)
    assert r.status_code == 204
    assert r.content == b""
    assert f"{SESSION_COOKIE}=" in _set_cookie(r)
    assert "max-age=0" in _set_cookie(r).lower()

    assert client.get(ME).status_code == 401
    assert client.get("/api/admin/categories").status_code == 401


def test_oturum_yokken_cikis_da_204(client):
    assert client.post(LOGOUT).status_code == 204


def test_me_cerezsiz_401(client):
    r = client.get(ME)
    assert r.status_code == 401
    assert r.json()["code"] == "UNAUTHENTICATED"


def _me_with(client, token: str):
    client.cookies.set(SESSION_COOKIE, token)
    return client.get(ME)


def test_suresi_dolmus_token_401(client, make_admin):
    admin = make_admin()
    assert _me_with(client, _token(str(admin.id), seconds=-1)).status_code == 401


def test_baska_anahtarla_imzali_token_401(client, make_admin):
    admin = make_admin()
    now = datetime.now(UTC)
    forged = jwt.encode(
        {"sub": str(admin.id), "iat": now, "exp": now + timedelta(hours=1)},
        "x" * 40,
        algorithm=JWT_ALGORITHM,
    )
    assert _me_with(client, forged).status_code == 401


def test_imzasiz_token_401(client, make_admin):
    admin = make_admin()
    unsigned = jwt.encode({"sub": str(admin.id)}, key=None, algorithm="none")
    assert _me_with(client, unsigned).status_code == 401


def test_bozuk_ya_da_exp_siz_token_401(client, make_admin):
    admin = make_admin()
    no_exp = jwt.encode(
        {"sub": str(admin.id), "iat": datetime.now(UTC)},
        get_settings().secret_key,
        algorithm=JWT_ALGORITHM,
    )
    assert _me_with(client, no_exp).status_code == 401
    assert _me_with(client, "bozuk.token.degeri").status_code == 401
    assert _me_with(client, _token("abc")).status_code == 401


def test_pasife_alinan_ya_da_olmayan_admin_tokeni_401(client, make_admin, db):
    admin = make_admin()
    token = _token(str(admin.id))
    assert _me_with(client, token).status_code == 200
    admin.is_active = False
    db.commit()
    assert _me_with(client, token).status_code == 401
    assert _me_with(client, _token("999999")).status_code == 401
