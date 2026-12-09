"""Herkese açık alerjen listesi ve arama (KARARLAR §6, §7.4, BR-11).

Arama: sorgu ve terimler normalize edilir; ad ya da eş anlamlıda kelime başı eşleşmesi
(" " + q, " " + terim içinde geçer). Birden fazla alerjen dönebilir. Arama terimi
saklanmaz ve loglanmaz.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Allergen
from app.schemas.allergen import AllergenPublic, AllergenRef, AllergenSearchOut
from app.services.normalization import normalize


def _active(db: Session) -> list[Allergen]:
    return list(
        db.scalars(
            select(Allergen).where(Allergen.is_active.is_(True)).order_by(Allergen.id)
        )
    )


def list_public(db: Session) -> list[AllergenPublic]:
    """GET /api/allergens: aktif alerjenler, id sırası."""
    return [AllergenPublic.model_validate(a) for a in _active(db)]


def _matches(query: str, allergen: Allergen) -> bool:
    needle = " " + query
    return any(
        needle in " " + normalize(term) for term in (allergen.name, *allergen.aliases)
    )


def search(db: Session, query: str) -> AllergenSearchOut:
    """POST /api/allergens/search. query şemada kırpılmış ve 2-60 karakter denetlenmiştir."""
    q = normalize(query)
    return AllergenSearchOut(
        matches=[
            AllergenRef(id=a.id, name=a.name) for a in _active(db) if _matches(q, a)
        ]
    )
