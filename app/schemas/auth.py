"""Giriş şemaları (KARARLAR §7, Giriş tablosu)."""

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    # Yalnızca "dolu metin" kuralı; e-posta biçimi burada denetlenmez (biçimsiz e-posta
    # da 401 ve tek mesaj alır, KARARLAR §7).
    email: str = Field(min_length=1, examples=["admin@safemenu.tr"])
    password: str = Field(min_length=1, examples=["••••••••••••"])


class AdminMe(BaseModel):
    email: str = Field(examples=["admin@safemenu.tr"])
