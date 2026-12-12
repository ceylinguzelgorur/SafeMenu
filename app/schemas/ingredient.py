"""Malzeme yönetimi şemaları (KARARLAR §7.3, §7.4). Örnekler seed/demo.json ile uyumludur."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from pydantic_core import PydanticCustomError

from app.models import RiskLevel
from app.schemas.meal import DbId

IngredientName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


class IngredientAllergenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allergen_id: DbId = Field(examples=[1])
    risk_level: RiskLevel = Field(examples=["contains"])


class IngredientIn(BaseModel):
    """POST ve PUT gövdesi. BR-4 (alerjen satırı XOR no_allergen_declared) serviste denetlenir."""

    model_config = ConfigDict(extra="forbid")

    name: IngredientName = Field(examples=["Tam buğday unu"])
    no_allergen_declared: bool = Field(default=False, examples=[False])
    allergens: list[IngredientAllergenIn] = Field(
        default_factory=list,
        examples=[[{"allergen_id": 1, "risk_level": "contains"}]],
    )

    @field_validator("allergens")
    @classmethod
    def no_duplicate_allergen(
        cls, value: list[IngredientAllergenIn]
    ) -> list[IngredientAllergenIn]:
        ids = [row.allergen_id for row in value]
        if len(set(ids)) != len(ids):
            raise PydanticCustomError(
                "duplicate", "Aynı alerjen bir malzemede iki kez seçilemez."
            )
        return value


class IngredientAllergenOut(BaseModel):
    allergen_id: int = Field(examples=[1])
    name: str = Field(examples=["Gluten"])
    risk_level: RiskLevel = Field(examples=["contains"])


class IngredientAdmin(BaseModel):
    """Admin malzeme (§7.3). `allergens` allergen_id sırasında."""

    id: int = Field(examples=[1])
    name: str = Field(examples=["Tam buğday unu"])
    no_allergen_declared: bool = Field(examples=[False])
    is_active: bool = Field(examples=[True])
    allergens: list[IngredientAllergenOut]
    # Malzemenin kullanıldığı aktif yemek sayısı (hesaplanmış; denetim kaydına girmez).
    active_meal_count: int = Field(examples=[2])
