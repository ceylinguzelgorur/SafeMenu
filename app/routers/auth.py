"""Giriş uç noktaları (KARARLAR §7, §9; FR-2.1, FR-2.2). Sözleşme dışı uç nokta eklenmez."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.errors import UnauthenticatedError
from app.core.ratelimit import LOGIN_LIMIT, limiter
from app.core.security import (
    CurrentAdmin,
    clear_session_cookie,
    create_session_token,
    require_origin,
    set_session_cookie,
)
from app.db import get_db
from app.schemas.auth import AdminMe, LoginIn
from app.schemas.errors import error_responses
from app.services import auth as service

logger = logging.getLogger("safemenu")

DB = Annotated[Session, Depends(get_db)]

LOGIN_FAILED_MESSAGE = "E-posta veya şifre hatalı."

router = APIRouter(
    prefix="/api/auth",
    tags=["giriş"],
    dependencies=[Depends(require_origin)],
)


@router.post(
    "/login",
    response_model=AdminMe,
    responses=error_responses(401, 403, 422, 429),
)
@limiter.limit(LOGIN_LIMIT)
def login(request: Request, response: Response, data: LoginIn, db: DB):
    """Doğru bilgide `safemenu_session` çerezi verir. Her kimlik bilgisi sorunu aynı 401."""
    admin = service.authenticate(db, data.email, data.password)
    if admin is None:
        # Başarısız giriş loglanır; gövde (e-posta, şifre) asla loglanmaz.
        client = request.client.host if request.client else "-"
        logger.warning("Başarısız giriş denemesi (istemci: %s)", client)
        raise UnauthenticatedError(LOGIN_FAILED_MESSAGE)
    set_session_cookie(response, create_session_token(admin))
    return AdminMe(email=admin.email)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(403),
)
def logout() -> Response:
    """Çerezi siler; oturum yoksa da 204."""
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_session_cookie(response)
    return response


@router.get("/me", response_model=AdminMe, responses=error_responses(401))
def me(admin: CurrentAdmin):
    return AdminMe(email=admin.email)
