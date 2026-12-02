from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, TimestampMixin
from app.models.category import Category
from app.models.ingredient import Ingredient


class Meal(TimestampMixin, Base):
    __tablename__ = "meals"
    __table_args__ = (
        CheckConstraint("price >= 0", name="price_non_negative"),
        Index(None, "category_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    normalized_name: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False
    )
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    # Yalnızca https:// (BR-12): şema doğrulaması zorlar.
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    is_available: Mapped[bool] = mapped_column(
        Boolean, server_default=true(), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=true(), nullable=False
    )

    category: Mapped[Category] = relationship(back_populates="meals")
    ingredient_links: Mapped[list["MealIngredient"]] = relationship(
        back_populates="meal", cascade="all, delete-orphan"
    )


class MealIngredient(TimestampMixin, Base):
    """Yemek-malzeme köprüsü. Yemekte en az 1 malzeme kuralı serviste (BR-5)."""

    __tablename__ = "meal_ingredients"
    __table_args__ = (Index(None, "ingredient_id"),)

    meal_id: Mapped[int] = mapped_column(
        ForeignKey("meals.id", ondelete="RESTRICT"), primary_key=True
    )
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="RESTRICT"), primary_key=True
    )

    meal: Mapped[Meal] = relationship(back_populates="ingredient_links")
    ingredient: Mapped[Ingredient] = relationship()
