"""Hata biçimi (KARARLAR §7, §7.1). Tüm hatalar {code, message} döner.

- 409: + reason, details [{entity_type, id, name, is_active}]
- 422: + fields [{field, rule}]; gönderilen değer yanıta ve loga girmez
- 404 / 405 / 429 / 500: varsayılan {detail} yerine aynı biçim
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.ratelimit import retry_after_seconds

logger = logging.getLogger("safemenu")

# Servis katmanının kullanabileceği isimli kurallar (KARARLAR §7.1, kapalı liste).
NAMED_RULES = frozenset({"unknown_reference", "duplicate", "invalid_range"})


class AppError(Exception):
    status_code = 500
    code = "INTERNAL_ERROR"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def body(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message}


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"


class ConflictError(AppError):
    status_code = 409
    code = "CONFLICT"
    REASONS = frozenset({"NAME_EXISTS", "IN_USE", "INACTIVE_DEPENDENCY", "REGULATED"})

    def __init__(
        self, message: str, *, reason: str, details: list[dict[str, Any]]
    ) -> None:
        if reason not in self.REASONS:
            raise ValueError(f"Tanımsız 409 reason: {reason}")
        super().__init__(message)
        self.reason = reason
        self.details = details

    def body(self) -> dict[str, Any]:
        return super().body() | {"reason": self.reason, "details": self.details}


class BusinessValidationError(AppError):
    """Servis katmanındaki 422 (ör. BR-4 ya da unknown_reference)."""

    status_code = 422
    code = "VALIDATION_ERROR"

    def __init__(
        self, fields: list[dict[str, str]], message: str = "Doğrulama hatası."
    ) -> None:
        for item in fields:
            rule = item["rule"]
            if not (rule in NAMED_RULES or rule.startswith("BR-")):
                raise ValueError(f"Kapalı listede olmayan rule: {rule}")
        super().__init__(message)
        self.fields = fields

    def body(self) -> dict[str, Any]:
        return super().body() | {"fields": self.fields}


class ForbiddenOriginError(AppError):
    status_code = 403
    code = "FORBIDDEN_ORIGIN"


class UnauthenticatedError(AppError):
    status_code = 401
    code = "UNAUTHENTICATED"


def _field_name(loc: tuple[Any, ...]) -> str:
    """('body', 'name') -> 'name'; ('query', 'status') -> 'status'; ('body',) -> 'body'.

    Liste sırası köşeli parantezle yazılır (KARARLAR §7.2):
    ('body', 'allergens', 0, 'risk_level') -> 'allergens[0].risk_level'.
    """
    parts = loc[1:] if len(loc) > 1 else loc
    name = ""
    for p in parts:
        if isinstance(p, int):
            name += f"[{p}]"
        else:
            name += f".{p}" if name else str(p)
    return name


def validation_fields(exc: RequestValidationError) -> list[dict[str, str]]:
    # Yalnızca konum ve hata türü alınır; 'input' ve 'ctx' (gönderilen değer) atılır.
    return [
        {"field": _field_name(err["loc"]), "rule": err["type"]} for err in exc.errors()
    ]


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.body())

    @app.exception_handler(RequestValidationError)
    async def request_validation(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "code": "VALIDATION_ERROR",
                "message": "Doğrulama hatası.",
                "fields": validation_fields(exc),
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        headers = dict(exc.headers or {})
        if exc.status_code == 404:
            body = {"code": "NOT_FOUND", "message": "Kayıt bulunamadı."}
        elif exc.status_code == 405:
            body = {
                "code": "METHOD_NOT_ALLOWED",
                "message": "Bu yöntem desteklenmiyor.",
            }
        elif exc.status_code == 429:  # giriş hız sınırı (slowapi)
            body = {
                "code": "TOO_MANY_REQUESTS",
                "message": "Çok fazla deneme. Lütfen biraz sonra tekrar deneyin.",
            }
            headers["Retry-After"] = str(retry_after_seconds(request))
        else:
            body = {"code": "INTERNAL_ERROR", "message": "Beklenmeyen hata."}
        return JSONResponse(
            status_code=exc.status_code, content=body, headers=headers or None
        )

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception) -> JSONResponse:
        # Yalnızca yöntem, yol ve hata türü loglanır; istek gövdesi asla.
        logger.error(
            "Beklenmeyen hata: %s %s (%s)",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        return JSONResponse(
            status_code=500,
            content={"code": "INTERNAL_ERROR", "message": "Beklenmeyen hata."},
        )
