"""Hata yanıtı şemaları (KARARLAR §7, §7.1). Yalnızca openapi.json belgelemesi içindir."""

from typing import Any

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    code: str = Field(examples=["NOT_FOUND"])
    message: str = Field(examples=["Kayıt bulunamadı."])


class ConflictDetail(BaseModel):
    entity_type: str = Field(examples=["meal"])
    id: int = Field(examples=[2])
    name: str = Field(examples=["Fırın Somon"])
    is_active: bool = Field(examples=[True])


class ConflictResponse(ErrorResponse):
    code: str = Field(examples=["CONFLICT"])
    reason: str = Field(examples=["IN_USE"])
    details: list[ConflictDetail]


class FieldError(BaseModel):
    field: str = Field(examples=["name"])
    rule: str = Field(examples=["string_too_long"])


class ValidationErrorResponse(ErrorResponse):
    code: str = Field(examples=["VALIDATION_ERROR"])
    fields: list[FieldError]


def error_responses(*codes: int) -> dict[int | str, dict[str, Any]]:
    """Uç nokta dekoratörlerine verilecek `responses=` sözlüğü."""
    models: dict[int, type[BaseModel]] = {
        401: ErrorResponse,
        403: ErrorResponse,
        404: ErrorResponse,
        409: ConflictResponse,
        422: ValidationErrorResponse,
        429: ErrorResponse,
    }
    return {code: {"model": models[code]} for code in codes}
