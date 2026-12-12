"""Müşteri menüsü, filtre ve alerjen araması (FR-1.x, KARARLAR §6, §7.4, BR-1..3, BR-8..11).

Veri bu dosyada kurulur (seed gerekmez). Elif'in bağımsız referans betiğiyle
(tests/expected) karşılaştırma tests/test_reference_expected.py'dedir.
"""

import logging
from decimal import Decimal

import pytest

from app.models import (
    Allergen,
    Category,
    Ingredient,
    IngredientAllergen,
    Meal,
    MealIngredient,
    RiskLevel,
)
from app.services.normalization import normalize

GLUTEN, YER_FISTIGI, SUT, SERT_KABUKLU, PASIF = 1, 5, 7, 8, 20


@pytest.fixture
def menu(db) -> dict[str, int]:
    """Karar tablosunun ve yayın koşulunun (BR-3) her durumunu içeren küçük menü."""
    for id_, name, aliases, active in [
        (GLUTEN, "Gluten", ["buğday", "çavdar", "arpa", "yulaf"], True),
        (YER_FISTIGI, "Yer fıstığı", ["fıstık", "fıstığı", "yerfıstığı"], True),
        (SUT, "Süt", ["laktoz", "kazein", "süt ürünleri", "peynir"], True),
        (
            SERT_KABUKLU,
            "Sert kabuklu meyveler",
            ["fındık", "ceviz", "antep fıstık", "antep fıstığı"],
            True,
        ),
        (PASIF, "Pasif ek alerjen", ["gizlimadde"], False),
    ]:
        db.add(
            Allergen(
                id=id_,
                name=name,
                normalized_name=normalize(name),
                aliases=aliases,
                is_active=active,
            )
        )

    def category(name, sort_order, active=True):
        c = Category(
            name=name,
            normalized_name=normalize(name),
            sort_order=sort_order,
            is_active=active,
        )
        db.add(c)
        return c

    ana = category("Ana yemekler", 1)
    tatli = category("Tatlılar", 0)
    eski = category("Eski kategori", 2, active=False)

    def ingredient(name, rows=(), declared=False, active=True):
        i = Ingredient(
            name=name,
            normalized_name=normalize(name),
            no_allergen_declared=declared,
            is_active=active,
        )
        i.allergen_links = [
            IngredientAllergen(allergen_id=a, risk_level=r) for a, r in rows
        ]
        db.add(i)
        return i

    C, T = RiskLevel.CONTAINS, RiskLevel.TRACE
    un = ingredient("Un", [(GLUTEN, C)])
    tereyagi = ingredient("Tereyağı", [(SUT, C)])
    cikolata = ingredient("Çikolata", [(SUT, T)])
    marul = ingredient("Göbek marul", declared=True)
    tavuk = ingredient("Izgara tavuk", declared=True)
    eksik = ingredient("Bilgisi eksik malzeme")  # BR-4 tamamlanmamış
    pasif = ingredient("Pasif malzeme", declared=True, active=False)
    findik = ingredient("Fındık", [(SERT_KABUKLU, C), (GLUTEN, T)])

    def meal(name, cat, ingredients, available=True, active=True, price="250.00"):
        m = Meal(
            name=name,
            normalized_name=normalize(name),
            description=f"{name} açıklaması",
            price=Decimal(price),
            category=cat,
            is_available=available,
            is_active=active,
        )
        m.ingredient_links = [MealIngredient(ingredient=i) for i in ingredients]
        db.add(m)
        return m

    meals = {
        "salata": meal("Izgara Tavuk Salata", ana, [tavuk, marul]),
        "borek": meal("Börek", ana, [un, tereyagi], price="120.5"),
        "tatli": meal("Çikolatalı tatlı", tatli, [cikolata, marul]),
        "tukendi": meal("Tükendi salata", ana, [marul], available=False),
        "eksik": meal("Eksik bilgili", ana, [marul, eksik]),
        "pasif_malzeme": meal("Pasif malzemeli", ana, [marul, pasif]),
        "pasif": meal("Pasif yemek", ana, [marul], active=False),
        "pasif_kategori": meal("Eski kategoride", eski, [marul]),
        "malzemesiz": meal("Malzemesiz", ana, []),
        "kek": meal("Fındıklı kek", ana, [findik]),
        "karisik": meal("Karışık", ana, [un, findik]),
    }
    db.commit()
    return {k: v.id for k, v in meals.items()}


def _filter(client, ids, hide_trace, **kw):
    return client.post(
        "/api/meals/filter", json={"allergen_ids": ids, "hide_trace": hide_trace}, **kw
    )


def _by_id(body) -> dict[int, dict]:
    return {m["id"]: m for m in body["meals"]}


def _rule(r) -> list[dict]:
    assert r.status_code == 422, r.text
    return r.json()["fields"]


# --- GET /api/meals ("Alerjim YOK") ----------------------------------------------


def test_menu_yayin_kosulu_sira_ve_nesne(client, menu):
    r = client.get("/api/meals")
    assert r.status_code == 200
    assert r.headers["Cache-Control"] == "no-store"
    body = r.json()
    assert body["generated_at"].endswith("Z")

    # BR-3: eksik bilgili, pasif malzemeli, pasif, pasif kategorideki ve malzemesiz yemek yok.
    # Sıra: kategori sort_order (Tatlılar 0, Ana yemekler 1), sonra id.
    assert [m["id"] for m in body["meals"]] == [
        menu["tatli"],
        menu["salata"],
        menu["borek"],
        menu["tukendi"],
        menu["kek"],
        menu["karisik"],
    ]
    salata = _by_id(body)[menu["salata"]]
    assert salata == {
        "id": menu["salata"],
        "name": "Izgara Tavuk Salata",
        "description": "Izgara Tavuk Salata açıklaması",
        "price": "250.00",
        "image_url": None,
        "category": {"id": salata["category"]["id"], "name": "Ana yemekler"},
        "ingredients": ["Göbek marul", "Izgara tavuk"],  # malzeme id sırası
        "is_available": True,
        "is_safe": None,
        "trace_allergens": [],
    }
    assert _by_id(body)[menu["borek"]]["price"] == "120.50"
    assert all(
        m["is_safe"] is None and m["trace_allergens"] == [] for m in body["meals"]
    )
    assert _by_id(body)[menu["tukendi"]]["is_available"] is False


# --- POST /api/meals/filter: karar tablosu ---------------------------------------


def test_switch_acik_icerir_ve_eser_gizli(client, menu):
    body = _filter(client, [SUT], True).json()
    meals = _by_id(body)
    assert menu["borek"] not in meals  # içerir
    assert menu["tatli"] not in meals  # eser, switch açık
    assert meals[menu["salata"]]["is_safe"] is True
    assert meals[menu["kek"]]["is_safe"] is True
    assert meals[menu["tukendi"]]["is_safe"] is False  # BR-8: tükendi rozetsiz
    assert all(m["trace_allergens"] == [] for m in body["meals"])


def test_switch_kapali_eser_listelenir_etiketli_rozetsiz(client, menu):
    meals = _by_id(_filter(client, [SUT], False).json())
    assert menu["borek"] not in meals  # içerir her zaman gizli
    tatli = meals[menu["tatli"]]
    assert tatli["trace_allergens"] == [{"id": SUT, "name": "Süt"}]
    assert tatli["is_safe"] is False
    assert meals[menu["salata"]]["is_safe"] is True


def test_eser_etiketi_yalnizca_secilen_alerjenleri_tasir(client, menu):
    # Kekte Gluten eseri var ama yalnızca Süt seçildi (BR-9).
    meals = _by_id(_filter(client, [SUT], False).json())
    assert meals[menu["kek"]]["trace_allergens"] == []
    assert meals[menu["kek"]]["is_safe"] is True

    meals = _by_id(_filter(client, [GLUTEN, SUT], False).json())
    assert meals[menu["kek"]]["trace_allergens"] == [{"id": GLUTEN, "name": "Gluten"}]
    assert meals[menu["tatli"]]["trace_allergens"] == [{"id": SUT, "name": "Süt"}]


def test_icerir_eserden_once_gelir(client, menu):
    # Karışık: Un (Gluten içerir) + Fındık (Gluten eser) -> içerir geçerli (BR-2).
    for hide_trace in (True, False):
        assert menu["karisik"] not in _by_id(
            _filter(client, [GLUTEN], hide_trace).json()
        )


def test_birden_fazla_alerjen_hepsine_gore_eler(client, menu):
    meals = _by_id(_filter(client, [GLUTEN, SERT_KABUKLU], True).json())
    assert set(meals) == {menu["tatli"], menu["salata"], menu["tukendi"]}


def test_hicbir_malzemede_olmayan_alerjen_tum_menu_guvenli(client, menu):
    # BS-3 / S11: kullanılmayan alerjen seçilirse tüm menü listelenir.
    body = _filter(client, [YER_FISTIGI], True).json()
    assert len(body["meals"]) == 6
    stokta = [m for m in body["meals"] if m["is_available"]]
    assert all(m["is_safe"] is True for m in stokta)


def test_yayinda_olmayan_yemek_filtrede_de_yok(client, menu):
    ids = set(_by_id(_filter(client, [YER_FISTIGI], False).json()))
    for key in ("eksik", "pasif_malzeme", "pasif", "pasif_kategori", "malzemesiz"):
        assert menu[key] not in ids


def test_tekrar_eden_kimlikler_sessizce_tekillesir(client, menu):
    r = _filter(client, [SUT, SUT, SUT], False)
    assert r.status_code == 200
    assert r.json()["meals"] == _filter(client, [SUT], False).json()["meals"]
    assert _filter(client, [SUT] * 60, True).status_code == 200  # tekilleşince 1


def test_filtre_ve_arama_origin_istemez(client, menu):
    no_origin = {"Origin": ""}
    assert _filter(client, [SUT], True, headers=no_origin).status_code == 200
    r = client.post("/api/allergens/search", json={"query": "süt"}, headers=no_origin)
    assert r.status_code == 200


# --- POST /api/meals/filter: 422 -------------------------------------------------


@pytest.mark.parametrize(
    ("body", "field", "rule"),
    [
        ({"allergen_ids": [], "hide_trace": True}, "allergen_ids", "too_short"),
        (
            {"allergen_ids": list(range(1, 52)), "hide_trace": True},
            "allergen_ids",
            "too_long",
        ),
        ({"allergen_ids": [SUT]}, "hide_trace", "missing"),
        ({"hide_trace": True}, "allergen_ids", "missing"),
        (
            {"allergen_ids": [0], "hide_trace": True},
            "allergen_ids[0]",
            "greater_than_equal",
        ),
        (
            {"allergen_ids": [2**40], "hide_trace": True},
            "allergen_ids[0]",
            "less_than_equal",
        ),
        ({"allergen_ids": [SUT], "hide_trace": True, "x": 1}, "x", "extra_forbidden"),
    ],
)
def test_filtre_sema_hatalari(client, menu, body, field, rule):
    assert {"field": field, "rule": rule} in _rule(
        client.post("/api/meals/filter", json=body)
    )


@pytest.mark.parametrize("bad_id", [999, PASIF])
def test_bilinmeyen_ya_da_pasif_alerjen_unknown_reference(client, menu, bad_id):
    r = _filter(client, [SUT, bad_id], True)
    assert _rule(r) == [{"field": "allergen_ids", "rule": "unknown_reference"}]
    assert str(bad_id) not in r.text


def test_secim_ve_arama_terimi_loglanmaz(client, menu, caplog):
    with caplog.at_level(logging.DEBUG):
        _filter(client, [SUT, GLUTEN], False)
        _filter(client, [999], False)
        client.post("/api/allergens/search", json={"query": "gizliterim"})
    assert "gizliterim" not in caplog.text
    assert "allergen_ids" not in caplog.text


# --- GET /api/allergens ve arama ------------------------------------------------


def test_alerjen_listesi_aktif_id_sirasi(client, menu):
    r = client.get("/api/allergens")
    assert r.status_code == 200
    body = r.json()
    assert [a["id"] for a in body] == [GLUTEN, YER_FISTIGI, SUT, SERT_KABUKLU]
    assert body[2] == {
        "id": SUT,
        "name": "Süt",
        "aliases": ["laktoz", "kazein", "süt ürünleri", "peynir"],
    }


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("fıstık", [YER_FISTIGI, SERT_KABUKLU]),  # KARARLAR §6 örneği
        ("FISTIK", [YER_FISTIGI, SERT_KABUKLU]),
        ("  Süt  ", [SUT]),
        ("peyn", [SUT]),  # eş anlamlıda kelime başı
        ("ürünleri", [SUT]),  # ikinci kelimenin başı
        ("ut", []),  # kelime ortası eşleşmez
        ("gizlimadde", []),  # pasif alerjen aranmaz
        ("kivi", []),  # tanımlı değil (BR-11)
    ],
)
def test_arama_kelime_basi_eslesmesi(client, menu, query, expected):
    r = client.post("/api/allergens/search", json={"query": query})
    assert r.status_code == 200
    matches = r.json()["matches"]
    assert [m["id"] for m in matches] == expected
    assert all(set(m) == {"id", "name"} for m in matches)


@pytest.mark.parametrize(
    ("query", "rule"),
    [
        ("a", "string_too_short"),
        ("   a  ", "string_too_short"),
        ("x" * 61, "string_too_long"),
    ],
)
def test_arama_kisa_ya_da_uzun_sorgu_422(client, menu, query, rule):
    r = client.post("/api/allergens/search", json={"query": query})
    assert _rule(r) == [{"field": "query", "rule": rule}]
