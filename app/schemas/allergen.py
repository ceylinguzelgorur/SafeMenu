"""Alerjen şemaları, herkese açık kısım (KARARLAR §7, §7.4). Örnekler SDD §5 ve KARARLAR §6 ile uyumludur."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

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
