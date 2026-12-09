"""Müşteri menüsü şemaları (KARARLAR §7, §7.3, §7.4). Örnekler SDD §5'teki filtre yanıtıyla aynıdır."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    field_validator,
)
from pydantic_core import PydanticCustomError

from app.schemas.allergen import AllergenRef

MAX_FILTER_ALLERGENS = 50
# Kimlik sütunları Postgres INTEGER; sınır dışı değer veritabanına gitmeden 422 alır.
MAX_DB_ID = 2_147_483_647

# Fiyat yanıtta her zaman iki ondalıklı metin ("250.00").
Price = Annotated[
    Decimal, PlainSerializer(lambda v: f"{v:.2f}", return_type=str, when_used="json")
]
AllergenId = Annotated[int, Field(ge=1, le=MAX_DB_ID)]


class CategoryRef(BaseModel):
    id: int = Field(examples=[1])
    name: str = Field(examples=["Ana yemekler"])


class MealPublic(BaseModel):
    """Yemek nesnesi. Yönetim alanları (is_active vb.) yoktur."""

    id: int = Field(examples=[1])
    name: str = Field(examples=["Izgara Tavuk Salata"])
    description: str | None = Field(examples=["Tavuklu ve marullu taze salata"])
    price: Price = Field(examples=["250.00"])
    image_url: str | None = Field(examples=[None])
    category: CategoryRef
    ingredients: list[str] = Field(
        examples=[["Göbek marul", "Izgara tavuk", "Zeytinyağı"]]
    )
    is_available: bool = Field(examples=[True])
    # GET /api/meals: null (değerlendirilmedi). Filtrede: stokta ve eser yoksa true (BR-8).
    is_safe: bool | None = Field(examples=[True])
    # Yalnızca seçilen alerjenler, yalnızca switch kapalıyken dolu (BR-9).
    trace_allergens: list[AllergenRef] = Field(examples=[[]])


class MenuOut(BaseModel):
    generated_at: datetime = Field(examples=["2026-11-21T14:40:00Z"])
    meals: list[MealPublic]


class MealFilterIn(BaseModel):
    """POST /api/meals/filter gövdesi. Seçim saklanmaz ve loglanmaz (BR-14)."""

    model_config = ConfigDict(extra="forbid")

    allergen_ids: list[AllergenId] = Field(examples=[[1, 7]])
    hide_trace: bool = Field(examples=[False])

    @field_validator("allergen_ids")
    @classmethod
    def dedupe_and_count(cls, value: list[int]) -> list[int]:
        # Tekrarlar sessizce atılır, sayı ondan sonra denetlenir (KARARLAR §7.4).
        unique = sorted(set(value))
        if not unique:
            raise PydanticCustomError("too_short", "En az bir alerjen seçilmelidir.")
        if len(unique) > MAX_FILTER_ALLERGENS:
            raise PydanticCustomError(
                "too_long",
                "En çok {max} alerjen seçilebilir.",
                {"max": MAX_FILTER_ALLERGENS},
            )
        return unique
