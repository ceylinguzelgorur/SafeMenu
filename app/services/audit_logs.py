"""Denetim kayıtlarını listeleme (FR-2.14, KARARLAR §7.4). Salt okunur.

Yeniden eskiye, en çok 100 kayıt. Tarih filtresi Europe/Istanbul takvim günüdür ve
gün sınırı Postgres'te hesaplanır (func.timezone); Python zoneinfo/tzdata kullanılmaz.
q, varlık adında normalize edilmiş alt metin arar (KARARLAR §6 ile aynı kural, SQL'de).
"""

from datetime import date

from sqlalchemy import Date, String, cast, func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models import Admin, AuditLog, EntityType
from app.schemas.audit import AuditLogOut
from app.services.normalization import normalize

MAX_AUDIT_LOGS = 100
LOCAL_TZ = "Europe/Istanbul"


def _normalized(column: ColumnElement[str]) -> ColumnElement[str]:
    """normalization.normalize() kuralının SQL karşılığı.

    Türkçe büyük harfler lower()'dan önce elle çevrilir: veritabanının yerel ayarı
    (ör. C) Türkçe harfleri küçültmese de sonuç aynı olur.
    """
    lowered = func.lower(func.translate(column, "İIŞĞÜÖÇÂ", "iışğüöçâ"))
    folded = func.translate(lowered, "ışğüöçâ", "isguoca")
    return func.btrim(func.regexp_replace(folded, r"\s+", " ", "g"))


def list_logs(
    db: Session,
    *,
    entity_type: EntityType | None = None,
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[AuditLogOut]:
    stmt = select(AuditLog, Admin.email).outerjoin(Admin, Admin.id == AuditLog.admin_id)
    if entity_type is not None:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    needle = normalize(q) if q else ""
    if needle:
        name = _normalized(cast(AuditLog.entity_name, String))
        stmt = stmt.where(name.contains(needle, autoescape=True))
    local_day = cast(func.timezone(LOCAL_TZ, AuditLog.created_at), Date)
    if date_from is not None:
        stmt = stmt.where(local_day >= date_from)
    if date_to is not None:
        stmt = stmt.where(local_day <= date_to)
    stmt = stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(
        MAX_AUDIT_LOGS
    )
    return [
        AuditLogOut(
            id=log.id,
            created_at=log.created_at,
            source=log.source,
            admin_email=email,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            entity_name=log.entity_name,
            before=log.before,
            after=log.after,
            affected_meal_ids=log.affected_meal_ids,
        )
        for log, email in db.execute(stmt)
    ]
