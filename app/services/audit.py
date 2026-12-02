"""Denetim kaydı yardımcısı (BR-13, KARARLAR §7.2, §7.5).

Kayıt, değişikliği yapan oturuma eklenir ve onunla AYNI işlemde commit edilir:
değişiklik geri alınırsa kayıt da kalmaz. Commit'i çağıran servis yapar.
Değişiklik yoksa (before == after) kayıt yazılmaz.
"""

from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditAction, AuditLog, AuditSource, EntityType


def record(
    db: Session,
    *,
    source: AuditSource,
    action: AuditAction,
    entity_type: EntityType,
    entity_id: int,
    entity_name: str,
    before: dict[str, Any] | None,
    after: dict[str, Any] | None,
    admin_id: int | None = None,
    affected_meal_ids: list[int] | None = None,
) -> AuditLog | None:
    if before is not None and before == after:
        return None
    if source is AuditSource.ADMIN and admin_id is None:
        raise ValueError("source=admin için admin_id zorunlu")
    log = AuditLog(
        admin_id=admin_id,
        source=source,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        entity_name=entity_name,
        before=before,
        after=after,
        affected_meal_ids=affected_meal_ids,
    )
    db.add(log)
    return log
