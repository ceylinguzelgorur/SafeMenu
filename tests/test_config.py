"""Yapılandırma kuralları (KARARLAR §9). .env dosyası okunmaz, değerler doğrudan verilir."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

GOOD_KEY = "k" * 48
GOOD_URL = "postgresql+psycopg://u:p@localhost:5432/safemenu"


@pytest.fixture(autouse=True)
def ortam_degiskenlerini_temizle(monkeypatch):
    """CI ya da kabukta tanımlı değişkenler testi etkilemesin."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def make(**overrides) -> Settings:
    values = {"secret_key": GOOD_KEY, "database_url": GOOD_URL} | overrides
    return Settings(_env_file=None, **values)


def test_gecerli_ayarlar_ve_varsayilanlar():
    s = make()
    assert s.app_env == "development"
    assert s.session_hours == 4
    assert s.cookie_secure is False
    assert s.enable_docs is False
    assert s.allowed_origins == ["http://localhost:8000"]


@pytest.mark.parametrize(
    "key",
    [
        "kisa",
        "x" * 31,
        "BURAYA_EN_AZ_32_BAYT_RASTGELE_DEGER",  # .env.example'dan kopyalanmış
    ],
)
def test_zayif_secret_key_reddedilir(key):
    with pytest.raises(ValidationError):
        make(secret_key=key)


def test_secret_key_zorunlu():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=GOOD_URL)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://u:p@localhost:5432/safemenu",  # sürücü belirtilmemiş
        "postgresql+psycopg://safemenu:BURAYA_YEREL_BIR_SIFRE@localhost:5432/safemenu",
    ],
)
def test_gecersiz_database_url_reddedilir(url):
    with pytest.raises(ValidationError):
        make(database_url=url)


def test_allowed_origins_virgulle_ayrilir():
    s = make(allowed_origins="http://localhost:8000, http://192.168.1.20:8000/")
    assert s.allowed_origins == ["http://localhost:8000", "http://192.168.1.20:8000"]


def test_app_env_yalnizca_iki_deger():
    assert make(app_env="production").app_env == "production"
    with pytest.raises(ValidationError):
        make(app_env="staging")
