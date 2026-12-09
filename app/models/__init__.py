"""Tüm modeller burada import edilir; Alembic metadata'yı buradan okur."""

from app.models.admin import Admin
from app.models.allergen import Allergen
from app.models.audit_log import AuditLog
from app.models.category import Category
from app.models.enums import AuditAction, AuditSource, EntityType, RiskLevel
from app.models.ingredient import Ingredient, IngredientAllergen
from app.models.meal import Meal, MealIngredient

__all__ = [
    "Admin",
    "Allergen",
    "AuditAction",
    "AuditLog",
    "AuditSource",
    "Category",
    "EntityType",
    "Ingredient",
    "IngredientAllergen",
    "Meal",
    "MealIngredient",
    "RiskLevel",
]
