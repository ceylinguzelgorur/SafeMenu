"""Denetim kaydı uç noktası (KARARLAR §7.4, FR-2.14). Yalnızca okuma; yazma yolu yoktur."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import CurrentAdmin
from app.db import get_db
from app.schemas.audit import AuditLogOut, AuditLogQuery
from app.schemas.errors import error_responses
from app.services import audit_logs as service

DB = Annotated[Session, Depends(get_db)]

admin_router = APIRouter(
    prefix="/api/admin/audit-logs",
    tags=["yönetim: denetim kayıtları"],
    responses=error_responses(401),
)


@admin_router.get("", response_model=list[AuditLogOut], responses=error_responses(422))
def admin_list_audit_logs(
    params: Annotated[AuditLogQuery, Query()], db: DB, admin: CurrentAdmin
):
    """Yeniden eskiye en çok 100 kayıt. from/to Europe/Istanbul günü, uçlar dahil;
    from > to ise 422 invalid_range. q varlık adında normalize edilmiş alt metin arar."""
    return service.list_logs(
        db,
        entity_type=params.entity_type,
        q=params.q,
        date_from=params.from_,
        date_to=params.to,
    )
