"""Filtre ve arama, bağımsız referans betiğinin beklenen sonuçlarıyla (KARARLAR §6, Ek A.3).

tests/expected/*.json dosyalarını scripts/reference_filter.py seed dosyalarından düz Python'la
üretir; bu test aynı seed'i uygulamaya yükleyip API yanıtlarını o dosyalarla birebir
karşılaştırır (sıra dahil). Beklenen sonuçlar ada göre yazıldığı için kimliklere bağlı değildir.
"""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.seed import DEMO_FILE, REFERENCE_FILE, load_demo, load_reference

EXPECTED = Path(__file__).resolve().parent / "expected"


def _load(name: str) -> dict:
    return json.loads((EXPECTED / name).read_text(encoding="utf-8"))


FILTER = _load("filter_expected.json")["scenarios"]
SEARCH = _load("search_expected.json")["cases"]


@pytest.fixture
def seeded(db, make_admin) -> None:
    # Admin önceden (düşük maliyetli hash ile) kurulur; seed onu atlar, bcrypt beklemez.
    make_admin()
    load_reference(
        db,
        json.loads(REFERENCE_FILE.read_text(encoding="utf-8")),
        admin_email=get_settings().admin_email,
        admin_password="kullanilmayan-sifre",  # admin zaten var, saklanmaz
    )
    load_demo(
        db,
        json.loads(DEMO_FILE.read_text(encoding="utf-8")),
        app_env="development",
    )


def _comparable(meal: dict) -> dict:
    """API yemeğini beklenen dosyanın biçimine çevirir."""
    return {
        "name": meal["name"],
        "category": meal["category"]["name"],
        "price": Decimal(meal["price"]),
        "is_available": meal["is_available"],
        "is_safe": meal["is_safe"],
        "trace_allergens": [a["name"] for a in meal["trace_allergens"]],
    }


def _expected(meal: dict) -> dict:
    return meal | {"price": Decimal(str(meal["price"]))}


def _filter_response(client, scenario: dict):
    if scenario["endpoint"] == "GET /api/meals":
        return client.get("/api/meals")
    assert scenario["endpoint"] == "POST /api/meals/filter", scenario["id"]
    ids = {a["name"]: a["id"] for a in client.get("/api/allergens").json()}
    return client.post(
        "/api/meals/filter",
        json={
            "allergen_ids": [ids[name] for name in scenario["allergens"]],
            "hide_trace": scenario["hide_trace"],
        },
    )


# Seed yüklemek pahalı olduğu için her dosya tek testte, tek yüklemeyle denetlenir;
# uyuşmayan senaryoların kimlikleri hata mesajında listelenir.


def test_filtre_referansla_ayni(client, seeded):
    failed = []
    for scenario in FILTER:
        r = _filter_response(client, scenario)
        expected = [_expected(m) for m in scenario["expected"]]
        if (
            r.status_code != 200
            or [_comparable(m) for m in r.json()["meals"]] != expected
        ):
            failed.append(scenario["id"])
    assert failed == [], f"Referanstan farklı senaryolar: {failed}"
    assert len(FILTER) == 13


def test_arama_referansla_ayni(client, seeded):
    failed = []
    for case in SEARCH:
        r = client.post("/api/allergens/search", json={"query": case["query"]})
        if case["expected"] == "INVALID":
            ok = r.status_code == 422
        else:
            ok = (
                r.status_code == 200
                and [m["name"] for m in r.json()["matches"]] == case["expected"]
            )
        if not ok:
            failed.append(case["id"])
    assert failed == [], f"Referanstan farklı arama durumları: {failed}"
    assert len(SEARCH) == 24
