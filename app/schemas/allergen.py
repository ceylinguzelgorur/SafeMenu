"""Alerjen şemaları: herkese açık kısım ve yönetim (KARARLAR §7, §7.3, §7.4).
Örnekler SDD §5, KARARLAR §6 ve seed/reference.json ile uyumludur."""

from typing import Annotated

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)
from pydantic_core import PydanticCustomError

from app.schemas.text import empty_to_none
from app.services.normalization import normalize

# Kırpıldıktan sonra 2-60 karakter (KARARLAR §7.4); kısa ya da uzunsa 422.
SearchQuery = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)
]


class AllergenPublic(BaseModel):
    """GET /api/allergens öğesi (aktif, id sırası)."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[7])
    name: str = Field(examples=["Süt"])
    aliases: list[str] = Field(
        examples=[["laktoz", "kazein", "süt ürünleri", "peynir"]]
    )


class AllergenSearchIn(BaseModel):
    """POST /api/allergens/search gövdesi. Terim saklanmaz ve loglanmaz (BR-11)."""

    model_config = ConfigDict(extra="forbid")

    query: SearchQuery = Field(examples=["fıstık"])


class AllergenRef(BaseModel):
    id: int = Field(examples=[5])
    name: str = Field(examples=["Yer fıstığı"])


class AllergenSearchOut(BaseModel):
    """Boş dizi = terim sistemde tanımlı değil (BR-11)."""

    matches: list[AllergenRef]


# --- Yönetim: alerjen (KARARLAR §7.1, §7.3, §7.4) -------------------------------------

MAX_ALIASES = 30

AllergenName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)
]
OfficialName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
# Boş ya da yalnızca boşluk null sayılır (§7.1).
OptionalOfficialName = Annotated[OfficialName | None, BeforeValidator(empty_to_none)]
Alias = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)
]


class AllergenIn(BaseModel):
    """POST ve PUT gövdesi. Yönetmelik alerjeninde yalnızca aliases değişebilir (servis)."""

    model_config = ConfigDict(extra="forbid")

    name: AllergenName = Field(examples=["Süt"])
    official_name: OptionalOfficialName = Field(
        default=None,
        examples=["Süt ve süt ürünleri (laktoz dahil)"],
    )
    aliases: list[Alias] = Field(
        default_factory=list,
        max_length=MAX_ALIASES,
        examples=[["laktoz", "kazein", "süt ürünleri", "peynir"]],
    )

    @field_validator("aliases")
    @classmethod
    def no_duplicate_alias(cls, value: list[str]) -> list[str]:
        # "Peynir" ve "peynir " normalize edilince aynıdır (§7.1).
        normalized = [normalize(a) for a in value]
        if len(set(normalized)) != len(normalized):
            raise PydanticCustomError("duplicate", "Aynı eş anlamlı iki kez yazılamaz.")
        return value


class AllergenAdmin(BaseModel):
    """Admin alerjen (§7.3)."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[7])
    name: str = Field(examples=["Süt"])
    official_name: str | None = Field(examples=["Süt ve süt ürünleri (laktoz dahil)"])
    aliases: list[str] = Field(
        examples=[["laktoz", "kazein", "süt ürünleri", "peynir"]]
    )
    is_regulated: bool = Field(examples=[True])
    is_active: bool = Field(examples=[True])
