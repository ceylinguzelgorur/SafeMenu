"""Giriş doğrulaması (FR-2.1, NFR-S4). Hata nedeni dışarıya söylenmez."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.models import Admin


def authenticate(db: Session, email: str, password: str) -> Admin | None:
    """Kayıt yok, pasif ya da şifre yanlışsa None. Her durumda bir bcrypt karşılaştırması yapılır."""
    admin = db.scalar(select(Admin).where(Admin.email == email.strip().lower()))
    if not verify_password(password, admin.password_hash if admin else None):
        return None
    if not admin.is_active:
        return None
    return admin
