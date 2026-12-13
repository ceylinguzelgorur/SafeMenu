"""Denetim kaydı listeleme şemaları (KARARLAR §7.3, §7.4; FR-2.14)."""

from datetime import UTC, date, datetime
from typing import Annotated, Any

from pydantic import BaseModel, Field, PlainSerializer, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError

from app.models.enums import AuditAction, AuditSource, EntityType

# Zaman damgası yanıtta ISO 8601 UTC, saniye hassasiyetinde ("2026-11-21T14:40:00Z").
UtcTimestamp = Annotated[
    datetime,
    PlainSerializer(
        lambda v: (
            v.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
        ),
        return_type=str,
        when_used="json",
    ),
]


class AuditLogQuery(BaseModel):
    """GET /api/admin/audit-logs sorgu parametreleri; hepsi isteğe bağlı.

    from ve to Europe/Istanbul takvim günüdür (YYYY-MM-DD), uçlar dahil; gün sınırı
    Postgres'te hesaplanır (servis). from > to ise 422 invalid_range.
    """

    entity_type: EntityType | None = Field(default=None, examples=["ingredient"])
    q: str | None = Field(default=None, examples=["tereyağı"])
    from_: date | None = Field(default=None, alias="from", examples=["2026-12-01"])
    to: date | None = Field(default=None, examples=["2026-12-12"])

    @field_validator("to")
    @classmethod
    def not_before_from(cls, value: date | None, info: ValidationInfo) -> date | None:
        start = info.data.get("from_")
        if value is not None and start is not None and start > value:
            raise PydanticCustomError(
                "invalid_range", "Başlangıç tarihi bitiş tarihinden sonra olamaz."
            )
        return value


class AuditLogOut(BaseModel):
    """Denetim kaydı (§7.3). admin_email seed ve CLI kayıtlarında null."""

    id: int = Field(examples=[42])
    created_at: UtcTimestamp = Field(examples=["2026-12-12T11:54:19Z"])
    source: AuditSource = Field(examples=["admin"])
    admin_email: str | None = Field(examples=["admin@safemenu.tr"])
    action: AuditAction = Field(examples=["update"])
    entity_type: EntityType = Field(examples=["ingredient"])
    entity_id: int = Field(examples=[12])
    entity_name: str = Field(examples=["Tereyağı"])
    before: dict[str, Any] | None = Field(
        examples=[
            {
                "id": 12,
                "name": "Tereyağı",
                "no_allergen_declared": False,
                "is_active": True,
                "allergens": [{"allergen_id": 7, "risk_level": "trace"}],
            }
        ]
    )
    after: dict[str, Any] | None = Field(
        examples=[
            {
                "id": 12,
                "name": "Tereyağı",
                "no_allergen_declared": False,
                "is_active": True,
                "allergens": [{"allergen_id": 7, "risk_level": "contains"}],
            }
        ]
    )
    affected_meal_ids: list[int] | None = Field(examples=[[3, 8]])
