"""Veritabanı enum'ları (KARARLAR §4). Değerler veritabanında küçük harfle saklanır."""

import enum

from sqlalchemy import Enum


class RiskLevel(str, enum.Enum):
    CONTAINS = "contains"
    TRACE = "trace"


class AuditSource(str, enum.Enum):
    ADMIN = "admin"
    SEED = "seed"
    CLI = "cli"


class AuditAction(str, enum.Enum):
    CREATE = "create"
    UPDATE = "update"
    DEACTIVATE = "deactivate"
    ACTIVATE = "activate"
    AVAILABILITY = "availability"


class EntityType(str, enum.Enum):
    MEAL = "meal"
    INGREDIENT = "ingredient"
    ALLERGEN = "allergen"
    CATEGORY = "category"


def pg_enum(enum_cls: type[enum.Enum], name: str) -> Enum:
    """Python enum'unu, üye adı yerine değeriyle saklanan Postgres enum'una çevirir."""
    return Enum(
        enum_cls,
        name=name,
        values_callable=lambda members: [m.value for m in members],
        validate_strings=True,
    )
