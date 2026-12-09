"""Giriş ve yönetim isteklerinin korumaları (KARARLAR §7.4, §9).

- Şifre: bcrypt (kütüphane doğrudan, passlib yok).
- Oturum: JWT (HS256) `safemenu_session` çerezinde; HttpOnly, SameSite=Strict, sabit süre
  (SESSION_HOURS, varsayılan 4 saat), yenileme yok.
- Origin: /api/auth/* ve /api/admin/* yazma isteklerinde zorunlu.

Token, çerez ve şifre hiçbir yerde loglanmaz.
"""

from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends, Request, Response
from fastapi.security import APIKeyCookie
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ForbiddenOriginError, UnauthenticatedError
from app.db import get_db
from app.models import Admin

WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

SESSION_COOKIE = "safemenu_session"
JWT_ALGORITHM = "HS256"
BCRYPT_MAX_BYTES = 72  # bcrypt bu uzunluğun üstünü kabul etmez

SESSION_MISSING_MESSAGE = "Oturum bulunamadı ya da süresi doldu. Lütfen giriş yapın."

# openapi.json'da çerezli kimlik doğrulamayı belgeler; eksik çerezde hatayı biz üretiriz.
session_cookie = APIKeyCookie(name=SESSION_COOKIE, auto_error=False)


def require_origin(request: Request) -> None:
    """Yazma isteklerinde Origin zorunlu ve izinli listede olmalı (KARARLAR §7.4)."""
    if request.method not in WRITE_METHODS:
        return
    origin = request.headers.get("origin")
    if origin is None or origin.rstrip("/") not in get_settings().allowed_origins:
        raise ForbiddenOriginError("İstek kaynağı (Origin) geçersiz.")


# --- Şifre -----------------------------------------------------------------------


def hash_password(password: str) -> str:
    """Seed ve testler için bcrypt özeti. 72 bayttan uzun şifre ValueError verir."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


@lru_cache
def _dummy_hash() -> bytes:
    # Kayıt bulunamadığında da bir bcrypt karşılaştırması yapılır; yanıt süresi
    # e-postanın sistemde olup olmadığını ele vermez.
    return bcrypt.hashpw(b"safemenu-dummy-password", bcrypt.gensalt())


def verify_password(password: str, password_hash: str | None) -> bool:
    raw = password.encode("utf-8")
    if password_hash is None or len(raw) > BCRYPT_MAX_BYTES:
        bcrypt.checkpw(raw[:BCRYPT_MAX_BYTES], _dummy_hash())
        return False
    try:
        return bcrypt.checkpw(raw, password_hash.encode("ascii"))
    except ValueError:  # bozuk ya da bcrypt olmayan özet
        return False


# --- Oturum (JWT çerezi) ---------------------------------------------------------


def create_session_token(admin: Admin) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(admin.id),
        "iat": now,
        "exp": now + timedelta(hours=get_settings().session_hours),
    }
    return jwt.encode(payload, get_settings().secret_key, algorithm=JWT_ALGORITHM)


def set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=settings.session_hours * 3600,
        path="/",
        httponly=True,
        samesite="strict",
        secure=settings.cookie_secure,
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite="strict",
        secure=get_settings().cookie_secure,
    )


def _admin_id_from_token(token: str) -> int | None:
    try:
        payload = jwt.decode(
            token,
            get_settings().secret_key,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "iat", "sub"]},
        )
        return int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None


def get_current_admin(
    db: Annotated[Session, Depends(get_db)],
    token: Annotated[str | None, Depends(session_cookie)],
) -> Admin:
    """Geçerli çerez + aktif admin; aksi hâlde 401 (NFR-S3)."""
    admin_id = _admin_id_from_token(token) if token else None
    admin = db.get(Admin, admin_id) if admin_id is not None else None
    if admin is None or not admin.is_active:
        raise UnauthenticatedError(SESSION_MISSING_MESSAGE)
    return admin


CurrentAdmin = Annotated[Admin, Depends(get_current_admin)]
