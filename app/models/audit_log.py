from typing import Any

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, CreatedAtMixin
from app.models.enums import AuditAction, AuditSource, EntityType, pg_enum


class AuditLog(CreatedAtMixin, Base):
    """Denetim kaydı. Yalnızca ekleme: güncelleme/silme yolu yoktur (BR-13)."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    # seed ve cli kayıtlarında boş.
    admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("admins.id", ondelete="RESTRICT"), nullable=True
    )
    source: Mapped[AuditSource] = mapped_column(
        pg_enum(AuditSource, "audit_source"), nullable=False
    )
    action: Mapped[AuditAction] = mapped_column(
        pg_enum(AuditAction, "audit_action"), nullable=False
    )
    entity_type: Mapped[EntityType] = mapped_column(
        pg_enum(EntityType, "entity_type"), nullable=False
    )
    # Dört varlık tablosuna mantıksal başvuru, FK değil.
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    entity_name: Mapped[str] = mapped_column(String(100), nullable=False)
    before: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    affected_meal_ids: Mapped[list[int] | None] = mapped_column(
        ARRAY(Integer), nullable=True
    )
