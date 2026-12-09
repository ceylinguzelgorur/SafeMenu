"""Ortak veritabanı katmanı: Base, kısıt isimlendirme kuralı, zaman damgası alanları,
bağlantı ve istek başına oturum (get_db).

Engine ilk kullanımda oluşturulur; modeller veritabanı olmadan import edilebilir.
"""

from collections.abc import Iterator
from datetime import datetime
from functools import lru_cache

from sqlalchemy import DateTime, Engine, MetaData, create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.core.config import get_settings

# Alembic'in kısıt adlarını her makinede aynı üretmesi için sabit kural.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class CreatedAtMixin:
    """Zaman damgası timestamptz (UTC), değeri veritabanı verir."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TimestampMixin(CreatedAtMixin):
    """created_at + updated_at (Audit_Logs dışındaki tüm tablolar)."""

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def get_db() -> Iterator[Session]:
    """FastAPI bağımlılığı: istek başına bir oturum. Commit'i servis yapar."""
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session
