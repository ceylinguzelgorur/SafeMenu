"""Yönetim isteklerinin ortak korumaları: Origin kontrolü ve geçerli admin.

GEÇİCİ (Hafta 1): get_current_admin çerez/JWT kontrol etmez; .env'deki ADMIN_EMAIL
hesabını döner. Sprint 2'deki giriş PR'ı (feat/auth-security) bu fonksiyonun gövdesini
gerçek JWT doğrulamasıyla değiştirir; çağıran kod değişmez.
"""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ForbiddenOriginError, UnauthenticatedError
from app.db import get_db
from app.models import Admin

WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def require_origin(request: Request) -> None:
    """Yazma isteklerinde Origin zorunlu ve izinli listede olmalı (KARARLAR §7.4)."""
    if request.method not in WRITE_METHODS:
        return
    origin = request.headers.get("origin")
    if origin is None or origin.rstrip("/") not in get_settings().allowed_origins:
        raise ForbiddenOriginError("İstek kaynağı (Origin) geçersiz.")


def get_current_admin(db: Annotated[Session, Depends(get_db)]) -> Admin:
    admin = db.scalar(
        select(Admin).where(
            Admin.email == get_settings().admin_email.lower(), Admin.is_active.is_(True)
        )
    )
    if admin is None:
        raise UnauthenticatedError("Oturum bulunamadı. Lütfen giriş yapın.")
    return admin


CurrentAdmin = Annotated[Admin, Depends(get_current_admin)]
