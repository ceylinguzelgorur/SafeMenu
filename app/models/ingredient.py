from sqlalchemy import Boolean, ForeignKey, Index, String, false, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, TimestampMixin
from app.models.allergen import Allergen
from app.models.enums import RiskLevel, pg_enum


class Ingredient(TimestampMixin, Base):
    __tablename__ = "ingredients"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    normalized_name: Mapped[str] = mapped_column(
        String(80), unique=True, nullable=False
    )
    # BR-4: alerjen satırı XOR no_allergen_declared, servis zorlar (422).
    no_allergen_declared: Mapped[bool] = mapped_column(
        Boolean, server_default=false(), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=true(), nullable=False
    )

    allergen_links: Mapped[list["IngredientAllergen"]] = relationship(
        back_populates="ingredient", cascade="all, delete-orphan"
    )


class IngredientAllergen(TimestampMixin, Base):
    """Malzeme-alerjen köprüsü. PK çifti, bir çiftte tek risk seviyesini garanti eder (BR-2)."""

    __tablename__ = "ingredient_allergens"
    __table_args__ = (Index(None, "allergen_id"),)

    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="RESTRICT"), primary_key=True
    )
    allergen_id: Mapped[int] = mapped_column(
        ForeignKey("allergens.id", ondelete="RESTRICT"), primary_key=True
    )
    risk_level: Mapped[RiskLevel] = mapped_column(
        pg_enum(RiskLevel, "risk_level"), nullable=False
    )

    ingredient: Mapped[Ingredient] = relationship(back_populates="allergen_links")
    allergen: Mapped[Allergen] = relationship()
