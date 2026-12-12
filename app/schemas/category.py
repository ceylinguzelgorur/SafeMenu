"""Kategori şemaları (KARARLAR §7, §7.3). Örnek değerler SDD §5'teki veriyle uyumludur."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

CategoryName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)
]


class CategoryIn(BaseModel):
    """POST ve PUT gövdesi: {name, sort_order}."""

    model_config = ConfigDict(extra="forbid")

    name: CategoryName = Field(examples=["Ana yemekler"])
    # KARARLAR §7 alan sınırları: 0 ile 9999 arası.
    sort_order: int = Field(default=0, ge=0, le=9999, examples=[1])


class CategoryPublic(BaseModel):
    """Herkese açık: GET /api/categories öğesi."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    name: str = Field(examples=["Ana yemekler"])
    sort_order: int = Field(examples=[1])


class CategoryAdmin(CategoryPublic):
    """Yönetim yanıtı; denetim kaydındaki before/after da bu biçimdedir (§7.5)."""

    is_active: bool = Field(examples=[True])
    active_meal_count: int = Field(examples=[7])
