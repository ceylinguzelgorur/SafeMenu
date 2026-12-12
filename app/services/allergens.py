"""Alerjen yönetimi iş kuralları (BR-6, BR-13, KARARLAR §7.1-7.4).

Her yazma işlemi: değişikliği yap -> denetim kaydı ekle -> tek commit.
Değişiklik yoksa commit ve denetim kaydı yok (§7.1).

Yönetmelikteki 14 alerjen (is_regulated): adı ve resmî adı değişmez, pasife alınamaz;
yalnızca eş anlamlıları düzenlenebilir (409 REGULATED, details []).
Aktif malzemede kullanılan alerjen pasife alınamaz (409 IN_USE, BR-6).
"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.models import (
    Admin,
    Allergen,
    AuditAction,
    AuditSource,
    EntityType,
    Ingredient,
    IngredientAllergen,
)
from app.schemas.allergen import AllergenAdmin, AllergenIn
from app.schemas.meal import MAX_DB_ID
from app.services import audit
from app.services.normalization import normalize

# --- Yardımcılar -----------------------------------------------------------------


def _to_admin(allergen: Allergen) -> AllergenAdmin:
    return AllergenAdmin.model_validate(allergen)


def _snapshot(obj: AllergenAdmin) -> dict:
    """Denetim kaydı için saklanan alanlar (§7.3) + id; seed'deki _allergen_snapshot ile
    aynı biçim. is_regulated kullanıcıyla değişmeyen bir özellik olduğu için girmez."""
    return {
        "id": obj.id,
        "name": obj.name,
        "official_name": obj.official_name,
        "aliases": list(obj.aliases),
        "is_active": obj.is_active,
    }


def _detail(entity_type: str, obj: Allergen | Ingredient) -> dict:
    return {
        "entity_type": entity_type,
        "id": obj.id,
        "name": obj.name,
        "is_active": obj.is_active,
    }


def _get(db: Session, allergen_id: int) -> Allergen:
    allergen = db.get(Allergen, allergen_id) if 1 <= allergen_id <= MAX_DB_ID else None
    if allergen is None:
        raise NotFoundError("Alerjen bulunamadı.")
    return allergen


def _regulated() -> ConflictError:
    return ConflictError(
        "Yönetmelik alerjeninin adı ve resmî adı değiştirilemez, pasife alınamaz. "
        "Yalnızca eş anlamlıları düzenlenebilir.",
        reason="REGULATED",
        details=[],
    )


def _name_conflict(existing: Allergen) -> ConflictError:
    if existing.is_active:
        message = "Bu adla bir alerjen zaten var."
    else:
        message = "Bu adla pasif bir alerjen var. Geri açılsın mı?"
    return ConflictError(
        message, reason="NAME_EXISTS", details=[_detail("allergen", existing)]
    )


def _ensure_name_free(
    db: Session, normalized: str, exclude_id: int | None = None
) -> None:
    stmt = select(Allergen).where(Allergen.normalized_name == normalized)
    if exclude_id is not None:
        stmt = stmt.where(Allergen.id != exclude_id)
    existing = db.scalar(stmt)
    if existing is not None:
        raise _name_conflict(existing)


def _commit(db: Session, normalized: str) -> None:
    """Eşzamanlı aynı ad (UNIQUE ihlali) da 409 olarak döner."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(Allergen).where(Allergen.normalized_name == normalized)
        )
        if existing is None:
            raise
        raise _name_conflict(existing) from None


def _record(
    db: Session,
    admin: Admin,
    action: AuditAction,
    allergen: Allergen,
    before: AllergenAdmin | None,
    after: AllergenAdmin,
) -> None:
    audit.record(
        db,
        source=AuditSource.ADMIN,
        admin_id=admin.id,
        action=action,
        entity_type=EntityType.ALLERGEN,
        entity_id=allergen.id,
        entity_name=allergen.name,
        before=_snapshot(before) if before is not None else None,
        after=_snapshot(after),
    )


# --- Okuma -----------------------------------------------------------------------


def list_admin(db: Session) -> list[AllergenAdmin]:
    """Pasifler dahil tüm alerjenler, id sırasında (yönetmelik sırası, sonra ek alerjenler)."""
    return [_to_admin(a) for a in db.scalars(select(Allergen).order_by(Allergen.id))]


# --- Yazma -----------------------------------------------------------------------


def create(db: Session, data: AllergenIn, admin: Admin) -> AllergenAdmin:
    """Yeni alerjen ek alerjendir (is_regulated = false). Mevcut malzemeler bu alerjen
    için "yok" sayılır; uyarıyı ekran gösterir (BR-17)."""
    normalized = normalize(data.name)
    _ensure_name_free(db, normalized)
    allergen = Allergen(
        name=data.name,
        normalized_name=normalized,
        official_name=data.official_name,
        aliases=list(data.aliases),
        is_regulated=False,
        is_active=True,
    )
    db.add(allergen)
    db.flush()
    after = _to_admin(allergen)
    _record(db, admin, AuditAction.CREATE, allergen, None, after)
    _commit(db, normalized)
    return after


def update(
    db: Session, allergen_id: int, data: AllergenIn, admin: Admin
) -> AllergenAdmin:
    allergen = _get(db, allergen_id)
    before = _to_admin(allergen)
    if allergen.is_regulated and (
        data.name != allergen.name or data.official_name != allergen.official_name
    ):
        raise _regulated()
    normalized = normalize(data.name)
    if normalized != allergen.normalized_name:
        _ensure_name_free(db, normalized, exclude_id=allergen.id)

    if (
        data.name == allergen.name
        and data.official_name == allergen.official_name
        and list(data.aliases) == list(allergen.aliases)
    ):
        return before  # değişiklik yok: commit ve denetim kaydı yok

    allergen.name = data.name
    allergen.normalized_name = normalized
    allergen.official_name = data.official_name
    allergen.aliases = list(data.aliases)
    db.flush()
    after = _to_admin(allergen)
    _record(db, admin, AuditAction.UPDATE, allergen, before, after)
    _commit(db, normalized)
    return after


def deactivate(db: Session, allergen_id: int, admin: Admin) -> AllergenAdmin:
    """Yönetmelik alerjeni 409 REGULATED; aktif malzemede kullanılıyorsa 409 IN_USE."""
    allergen = _get(db, allergen_id)
    if allergen.is_regulated:
        raise _regulated()
    before = _to_admin(allergen)
    if not allergen.is_active:
        return before
    ingredients = list(
        db.scalars(
            select(Ingredient)
            .join(IngredientAllergen, IngredientAllergen.ingredient_id == Ingredient.id)
            .where(
                IngredientAllergen.allergen_id == allergen.id,
                Ingredient.is_active.is_(True),
            )
            .order_by(Ingredient.id)
        )
    )
    if ingredients:
        raise ConflictError(
            f"Bu alerjen {len(ingredients)} aktif malzemede kullanılıyor.",
            reason="IN_USE",
            details=[_detail("ingredient", i) for i in ingredients],
        )
    allergen.is_active = False
    return _save_flag(db, allergen, before, admin, AuditAction.DEACTIVATE)


def activate(db: Session, allergen_id: int, admin: Admin) -> AllergenAdmin:
    """Yönetmelik alerjeni her zaman aktiftir; işlem etkisizdir (200)."""
    allergen = _get(db, allergen_id)
    before = _to_admin(allergen)
    if allergen.is_active:
        return before
    allergen.is_active = True
    return _save_flag(db, allergen, before, admin, AuditAction.ACTIVATE)


def _save_flag(
    db: Session,
    allergen: Allergen,
    before: AllergenAdmin,
    admin: Admin,
    action: AuditAction,
) -> AllergenAdmin:
    db.flush()
    after = _to_admin(allergen)
    _record(db, admin, action, allergen, before, after)
    db.commit()
    return after
