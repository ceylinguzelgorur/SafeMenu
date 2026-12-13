"""Müşteri menüsü şemaları (KARARLAR §7, §7.3, §7.4). Örnekler SDD §5'teki filtre yanıtıyla aynıdır."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    field_validator,
)
from pydantic_core import PydanticCustomError

from app.schemas.allergen import AllergenRef
from app.schemas.text import empty_to_none

MAX_FILTER_ALLERGENS = 50
# Kimlik sütunları Postgres INTEGER; sınır dışı değer veritabanına gitmeden 422 alır.
MAX_DB_ID = 2_147_483_647

# Fiyat yanıtta her zaman iki ondalıklı metin ("250.00").
Price = Annotated[
    Decimal, PlainSerializer(lambda v: f"{v:.2f}", return_type=str, when_used="json")
]
AllergenId = Annotated[int, Field(ge=1, le=MAX_DB_ID)]
DbId = Annotated[int, Field(ge=1, le=MAX_DB_ID)]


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


# --- Yönetim: yemek (KARARLAR §7.3, §7.4) --------------------------------------------


MealName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
MealDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=500)
]
# Boş ya da yalnızca boşluk null sayılır (§7.1).
OptionalDescription = Annotated[MealDescription | None, BeforeValidator(empty_to_none)]
# BR-12: yalnızca https:// ile başlayan adres.
ImageUrl = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^https://"),
]
MealPrice = Annotated[Decimal, Field(ge=0, le=Decimal("99999999.99"), decimal_places=2)]


class MealIn(BaseModel):
    """POST ve PUT gövdesi. is_available bu yoldan değişmez (PATCH availability)."""

    model_config = ConfigDict(extra="forbid")

    name: MealName = Field(examples=["Izgara Tavuk Salata"])
    description: OptionalDescription = Field(
        default=None, examples=["Tavuklu ve marullu taze salata"]
    )
    price: MealPrice = Field(examples=["250.00"])
    image_url: Annotated[ImageUrl | None, BeforeValidator(empty_to_none)] = Field(
        default=None, examples=[None]
    )
    category_id: DbId = Field(examples=[1])
    ingredient_ids: list[DbId] = Field(examples=[[17, 18, 20]])

    @field_validator("ingredient_ids")
    @classmethod
    def at_least_one_unique(cls, value: list[int]) -> list[int]:
        if not value:  # BR-5: en az 1 malzeme
            raise PydanticCustomError("BR-5", "Yemek en az 1 malzeme içermelidir.")
        if len(set(value)) != len(value):
            raise PydanticCustomError("duplicate", "Aynı malzeme iki kez seçilemez.")
        return value


class MealAllergenPreviewIn(BaseModel):
    """POST /api/admin/meals/preview-allergens gövdesi. Boş dizi olabilir (KARARLAR §7.4)."""

    model_config = ConfigDict(extra="forbid")

    ingredient_ids: list[DbId] = Field(examples=[[17, 18, 20]])

    @field_validator("ingredient_ids")
    @classmethod
    def unique(cls, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise PydanticCustomError("duplicate", "Aynı malzeme iki kez seçilemez.")
        return value


class MealAllergenPreviewOut(BaseModel):
    """Seçilen malzemelerden türetilen alerjenler (BR-2), alerjen id sırası.

    Aynı alerjen hem içerir hem eser olarak geliyorsa yalnızca contains'te yer alır.
    Yalnızca önizlemedir; kaydedilmez, denetim kaydı yazılmaz.
    """

    contains: list[AllergenRef] = Field(examples=[[{"id": 7, "name": "Süt"}]])
    trace: list[AllergenRef] = Field(examples=[[{"id": 1, "name": "Gluten"}]])


class MealAvailabilityIn(BaseModel):
    """PATCH /api/admin/meals/{id}/availability gövdesi."""

    model_config = ConfigDict(extra="forbid")

    is_available: bool = Field(examples=[False])


class IngredientRef(BaseModel):
    id: int = Field(examples=[17])
    name: str = Field(examples=["Göbek marul"])


class MealAdmin(BaseModel):
    """Admin yemeği (§7.3). Malzemeler id sırasındadır."""

    id: int = Field(examples=[1])
    name: str = Field(examples=["Izgara Tavuk Salata"])
    description: str | None = Field(examples=["Tavuklu ve marullu taze salata"])
    price: Price = Field(examples=["250.00"])
    image_url: str | None = Field(examples=[None])
    category: CategoryRef
    ingredients: list[IngredientRef] = Field(
        examples=[
            [
                {"id": 17, "name": "Göbek marul"},
                {"id": 18, "name": "Izgara tavuk"},
                {"id": 20, "name": "Zeytinyağı"},
            ]
        ]
    )
    is_available: bool = Field(examples=[True])
    is_active: bool = Field(examples=[True])
