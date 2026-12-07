"""Uygulama yapılandırması (KARARLAR §9). Değerler .env dosyasından ve ortamdan okunur.

Zayıf ya da şablondan kopyalanmış SECRET_KEY ile uygulama açılmaz.
ADMIN_PASSWORD burada zorunlu değildir; uzunluk kontrolünü seed yapar.
"""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

MIN_SECRET_KEY_BYTES = 32
# .env.example'daki yer tutucular; kopyalanıp doldurulmadan bırakılırsa reddedilir.
PLACEHOLDER_MARKERS = ("BURAYA", "EN_AZ_")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # POSTGRES_* yalnızca docker compose içindir
    )

    app_env: Literal["development", "production"] = "development"
    secret_key: str
    database_url: str
    admin_email: str = "admin@safemenu.tr"
    admin_password: str | None = None
    cookie_secure: bool = False
    allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:8000"]
    )
    enable_docs: bool = False
    session_hours: int = Field(default=4, gt=0)

    @field_validator("secret_key")
    @classmethod
    def secret_key_must_be_strong(cls, value: str) -> str:
        if any(marker in value for marker in PLACEHOLDER_MARKERS):
            raise ValueError(
                "SECRET_KEY şablondaki yer tutucu; rastgele bir değer girin"
            )
        if len(value.encode("utf-8")) < MIN_SECRET_KEY_BYTES:
            raise ValueError(f"SECRET_KEY en az {MIN_SECRET_KEY_BYTES} bayt olmalı")
        return value

    @field_validator("database_url")
    @classmethod
    def database_url_must_use_psycopg(cls, value: str) -> str:
        if not value.startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL 'postgresql+psycopg://' ile başlamalı")
        if any(marker in value for marker in PLACEHOLDER_MARKERS):
            raise ValueError("DATABASE_URL şablondaki yer tutucuyu içeriyor")
        return value

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [o.strip().rstrip("/") for o in value.split(",") if o.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
