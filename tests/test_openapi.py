"""openapi.json sözleşme testi (KARARLAR §7.5, §14 Sprint 3).

openapi.json elle yazılmaz, koddan üretilir. Bu testler:
  1. repodaki dosyanın koddan üretilenle birebir aynı olduğunu,
  2. uç nokta kümesinin KARARLAR §7.4'teki sözleşmeyle aynı olduğunu (eksik ya da fazla yok),
  3. hata yanıtlarının §7.5 kuralına göre belgelendiğini (401, 403, 404, 409, 422)
denetler. Veritabanı gerekmez.
"""

import json
import re
from pathlib import Path

import pytest

from scripts.export_openapi import render

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "openapi.json"

# KARARLAR §7.4 (v0.9): sözleşmedeki uç noktaların tamamı. Yeni uç nokta önce
# KARARLAR'a yazılır, sonra buraya ve koda eklenir.
CONTRACT = {
    ("GET", "/health"),
    ("GET", "/api/allergens"),
    ("POST", "/api/allergens/search"),
    ("GET", "/api/categories"),
    ("GET", "/api/meals"),
    ("POST", "/api/meals/filter"),
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/logout"),
    ("GET", "/api/auth/me"),
    ("GET", "/api/admin/categories"),
    ("POST", "/api/admin/categories"),
    ("PUT", "/api/admin/categories/{category_id}"),
    ("POST", "/api/admin/categories/{category_id}/deactivate"),
    ("POST", "/api/admin/categories/{category_id}/activate"),
    ("GET", "/api/admin/meals"),
    ("POST", "/api/admin/meals"),
    ("POST", "/api/admin/meals/preview-allergens"),
    ("PUT", "/api/admin/meals/{meal_id}"),
    ("PATCH", "/api/admin/meals/{meal_id}/availability"),
    ("POST", "/api/admin/meals/{meal_id}/deactivate"),
    ("POST", "/api/admin/meals/{meal_id}/activate"),
    ("GET", "/api/admin/ingredients"),
    ("POST", "/api/admin/ingredients"),
    ("PUT", "/api/admin/ingredients/{ingredient_id}"),
    ("POST", "/api/admin/ingredients/{ingredient_id}/deactivate"),
    ("POST", "/api/admin/ingredients/{ingredient_id}/activate"),
    ("GET", "/api/admin/allergens"),
    ("POST", "/api/admin/allergens"),
    ("PUT", "/api/admin/allergens/{allergen_id}"),
    ("POST", "/api/admin/allergens/{allergen_id}/deactivate"),
    ("POST", "/api/admin/allergens/{allergen_id}/activate"),
    ("GET", "/api/admin/audit-logs"),
}

WRITE_METHODS = {"POST", "PUT", "PATCH"}
# Çerez kullanmayan herkese açık POST'lar Origin kontrolünden muaftır (§7.1).
ORIGIN_EXEMPT = {("POST", "/api/allergens/search"), ("POST", "/api/meals/filter")}

ERROR_SCHEMA = {
    "401": "ErrorResponse",
    "403": "ErrorResponse",
    "404": "ErrorResponse",
    "409": "ConflictResponse",
    "422": "ValidationErrorResponse",
    "429": "ErrorResponse",
}


@pytest.fixture(scope="module")
def spec() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8"))


def _operations(spec: dict):
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            yield method.upper(), path, op


def test_openapi_json_koddan_uretilenle_ayni():
    """Fark varsa: python scripts/export_openapi.py ile yeniden üretin."""
    assert FILE.read_text(encoding="utf-8") == render(), (
        "openapi.json güncel değil: python scripts/export_openapi.py"
    )


def test_uc_noktalar_sozlesmeyle_ayni(spec):
    actual = {(m, p) for m, p, _ in _operations(spec)}
    assert actual - CONTRACT == set(), "sözleşmede olmayan uç nokta (CLAUDE.md)"
    assert CONTRACT - actual == set(), "sözleşmedeki uç nokta kodda yok"


def test_yonetim_uclari_401_belgeler(spec):
    missing = [
        (m, p)
        for m, p, op in _operations(spec)
        if p.startswith("/api/admin/") and "401" not in op["responses"]
    ]
    assert missing == []


def test_origin_isteyen_yazma_istekleri_403_belgeler(spec):
    missing = [
        (m, p)
        for m, p, op in _operations(spec)
        if m in WRITE_METHODS
        and p.startswith(("/api/admin/", "/api/auth/"))
        and (m, p) not in ORIGIN_EXEMPT
        and "403" not in op["responses"]
    ]
    assert missing == []


def test_kimlikli_yollar_404_belgeler(spec):
    missing = [
        (m, p)
        for m, p, op in _operations(spec)
        if re.search(r"\{\w+_id\}", p) and "404" not in op["responses"]
    ]
    assert missing == []


def test_govdeli_istekler_422_belgeler(spec):
    missing = [
        (m, p)
        for m, p, op in _operations(spec)
        if "requestBody" in op and "422" not in op["responses"]
    ]
    assert missing == []


def test_hata_yanitlari_ortak_semayi_kullanir(spec):
    """4xx yanıtlar §7.1 biçimindeki şemalara bağlı; FastAPI'nin varsayılanı yok."""
    wrong = []
    for m, p, op in _operations(spec):
        for code, resp in op["responses"].items():
            if not code.startswith("4"):
                continue
            refs = re.findall(r"#/components/schemas/(\w+)", json.dumps(resp))
            if refs != [ERROR_SCHEMA.get(code)]:
                wrong.append((m, p, code, refs))
    assert wrong == []
    assert "HTTPValidationError" not in spec["components"]["schemas"]


def test_herkese_acik_uclar_cerez_istemez(spec):
    """Yönetim ve /me dışındaki uçlarda 401 belgelenmez (herkese açık, §5.5)."""
    public = [
        (m, p)
        for m, p, op in _operations(spec)
        if not p.startswith(("/api/admin/", "/api/auth/")) and "401" in op["responses"]
    ]
    assert public == []
