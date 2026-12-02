from sqlalchemy import Boolean, String, Text, false, text, true
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin


class Allergen(TimestampMixin, Base):
    __tablename__ = "allergens"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    normalized_name: Mapped[str] = mapped_column(
        String(60), unique=True, nullable=False
    )
    official_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    aliases: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default=text("'{}'"), nullable=False
    )
    # Yönetmelikteki 14 alerjen: adı değişmez, pasife alınamaz (servis kuralı, BR-6).
    is_regulated: Mapped[bool] = mapped_column(
        Boolean, server_default=false(), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=true(), nullable=False
    )
