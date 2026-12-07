from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Integer, String, text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.meal import Meal


class Category(TimestampMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint("sort_order >= 0", name="sort_order_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    normalized_name: Mapped[str] = mapped_column(
        String(60), unique=True, nullable=False
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=true(), nullable=False
    )

    meals: Mapped[list["Meal"]] = relationship(back_populates="category")
