#!/usr/bin/env python3
"""SafeMenu bağımsız referans hesaplayıcı.

Bu betik uygulama kodundan BAĞIMSIZDIR (app/ içinden hiçbir şey import etmez, yalnızca
standart kütüphane kullanır). Amaçları:

1. seed/reference.json ve seed/demo.json dosyalarını doğrulamak,
2. filtre ve arama için "beklenen sonuçları" düz Python ile hesaplamak,
3. SRS Ek A.1 / A.2 / A.3 dosyalarını ve tests/expected/*.json dosyalarını üretmek.

Kullanım:
    python scripts/reference_filter.py            # doğrular ve dosyaları üretir
    python scripts/reference_filter.py --check    # doğrular, üretilen dosyalar diskteki ile
                                                   # farklıysa hata verir (CI için)

Uygulamadaki filtre kodu bu betikten KOPYALANMAMALIDIR. Test, uygulamanın sonucunu bu betiğin
sonucuyla karşılaştırır; ikisi aynı hatayı yapmasın diye ayrı yazılırlar.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "seed" / "reference.json"
DEMO = ROOT / "seed" / "demo.json"
DOCS = ROOT / "docs"
EXPECTED = ROOT / "tests" / "expected"

GENERATED = (
    "<!-- Bu dosya scripts/reference_filter.py ile seed/*.json dosyalarından üretilmiştir. "
    "Elle düzenlemeyin; seed dosyasını değiştirip betiği yeniden çalıştırın. -->\n\n"
)
RISKS = {"contains", "trace"}
MIN_QUERY_LEN = 2


# --------------------------------------------------------------------------- normalizasyon
_TR_FOLD = str.maketrans(
    {
        "ı": "i",
        "ş": "s",
        "ğ": "g",
        "ü": "u",
        "ö": "o",
        "ç": "c",
        "â": "a",
        "î": "i",
        "û": "u",
    }
)


def normalize(text: str) -> str:
    """Arama ve benzersizlik için normalizasyon.

    Python'un "İ".lower() sonucu birleşik noktalı karakter ürettiği için İ ve I elle çevrilir.
    Sonra küçük harfe çevrilir, Türkçe karakterler ASCII karşılığına eşitlenir ve boşluklar
    tek boşluğa indirilir.
    """
    t = text.replace("İ", "i").replace("I", "ı").lower().translate(_TR_FOLD)
    return " ".join(t.split())


# --------------------------------------------------------------------------- yükleme/doğrulama
def load() -> tuple[dict, dict]:
    ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
    demo = json.loads(DEMO.read_text(encoding="utf-8"))
    return ref, demo


def validate(ref: dict, demo: dict) -> None:
    errors: list[str] = []

    allergens = ref["allergens"]
    if len(allergens) != 14:
        errors.append(f"Referans alerjen sayısı 14 olmalı, {len(allergens)} bulundu.")
    seen = set()
    for a in allergens:
        n = normalize(a["name"])
        if n in seen:
            errors.append(f"Alerjen adı tekrar ediyor: {a['name']}")
        seen.add(n)
        if not a.get("is_regulated"):
            errors.append(f"Referans alerjen is_regulated olmalı: {a['name']}")
        if not a.get("aliases"):
            errors.append(f"Alerjenin eş anlamlısı yok: {a['name']}")
        if len({normalize(x) for x in a["aliases"]}) != len(a["aliases"]):
            errors.append(f"Alerjenin eş anlamlıları tekrar ediyor: {a['name']}")
    allergen_names = {a["name"] for a in allergens}

    cat_names = set()
    for c in demo["categories"]:
        n = normalize(c["name"])
        if n in cat_names:
            errors.append(f"Kategori adı tekrar ediyor: {c['name']}")
        cat_names.add(n)
    cat_by_name = {c["name"]: c for c in demo["categories"]}

    ing_names: set[str] = set()
    for i in demo["ingredients"]:
        n = normalize(i["name"])
        if n in ing_names:
            errors.append(f"Malzeme adı tekrar ediyor: {i['name']}")
        ing_names.add(n)
        rows = i.get("allergens", [])
        declared = i.get("no_allergen_declared", False)
        if rows and declared:
            errors.append(
                f"Malzeme hem alerjen satırı taşıyor hem 'alerjen içermez' onaylı: {i['name']}"
            )
        if not rows and not declared:
            errors.append(
                f"Malzemede alerjen bilgisi yok (satır yok ve onay yok): {i['name']}"
            )
        pairs = set()
        for r in rows:
            if r["allergen"] not in allergen_names:
                errors.append(
                    f"Malzeme ({i['name']}) bilinmeyen alerjen kullanıyor: {r['allergen']}"
                )
            if r["risk"] not in RISKS:
                errors.append(f"Malzeme ({i['name']}) geçersiz risk: {r['risk']}")
            if r["allergen"] in pairs:
                errors.append(
                    f"Malzeme ({i['name']}) aynı alerjeni iki kez içeriyor: {r['allergen']}"
                )
            pairs.add(r["allergen"])
    ing_by_name = {i["name"]: i for i in demo["ingredients"]}

    meal_names: set[str] = set()
    for m in demo["meals"]:
        n = normalize(m["name"])
        if n in meal_names:
            errors.append(f"Yemek adı tekrar ediyor: {m['name']}")
        meal_names.add(n)
        if m["category"] not in cat_by_name:
            errors.append(
                f"Yemek ({m['name']}) bilinmeyen kategori kullanıyor: {m['category']}"
            )
        if not m["ingredients"]:
            errors.append(f"Yemekte malzeme yok: {m['name']}")
        for x in m["ingredients"]:
            if x not in ing_by_name:
                errors.append(f"Yemek ({m['name']}) bilinmeyen malzeme kullanıyor: {x}")
        if len(set(m["ingredients"])) != len(m["ingredients"]):
            errors.append(f"Yemekte aynı malzeme iki kez var: {m['name']}")
        if not (0 <= m["price"] <= 99999999.99):
            errors.append(f"Yemek fiyatı geçersiz: {m['name']}")
        if not isinstance(m["is_available"], bool):
            errors.append(f"is_available bool olmalı: {m['name']}")

    if errors:
        print("DOĞRULAMA HATALARI:", file=sys.stderr)
        for e in errors:
            print(" -", e, file=sys.stderr)
        sys.exit(1)


# --------------------------------------------------------------------------- hesaplama
class Model:
    def __init__(self, ref: dict, demo: dict):
        self.allergens = ref["allergens"]
        self.allergen_order = {a["name"]: i for i, a in enumerate(self.allergens)}
        self.ing = {i["name"]: i for i in demo["ingredients"]}
        self.categories = demo["categories"]
        self.cat_order = {c["name"]: c["sort_order"] for c in self.categories}
        # Sıralama: kategori sırası, sonra ekleme sırası (seed'deki sıra = id sırası)
        self.meals = sorted(
            [dict(m, _idx=i) for i, m in enumerate(demo["meals"])],
            key=lambda m: (self.cat_order[m["category"]], m["_idx"]),
        )

    def derive(self, meal: dict) -> dict[str, str]:
        """Yemeğin alerjenleri malzemelerinden türetilir; contains, trace'e baskındır."""
        d: dict[str, str] = {}
        for name in meal["ingredients"]:
            for row in self.ing[name].get("allergens", []):
                a, r = row["allergen"], row["risk"]
                if r == "contains":
                    d[a] = "contains"
                elif d.get(a) != "contains":
                    d[a] = "trace"
        return d

    def filter(self, selected: list[str], hide_trace: bool) -> list[dict]:
        if not selected:
            raise ValueError("Filtre için en az bir alerjen seçilmeli")
        sel = sorted(selected, key=lambda a: self.allergen_order[a])
        out = []
        for m in self.meals:
            d = self.derive(m)
            if any(d.get(a) == "contains" for a in sel):
                continue
            trace = [a for a in sel if d.get(a) == "trace"]
            if trace and hide_trace:
                continue
            out.append(
                {
                    "name": m["name"],
                    "category": m["category"],
                    "price": m["price"],
                    "is_available": m["is_available"],
                    "is_safe": (not trace) and m["is_available"],
                    "trace_allergens": trace,
                }
            )
        return out

    def unfiltered(self) -> list[dict]:
        return [
            {
                "name": m["name"],
                "category": m["category"],
                "price": m["price"],
                "is_available": m["is_available"],
                "is_safe": None,
                "trace_allergens": [],
            }
            for m in self.meals
        ]

    def search(self, query: str) -> list[str] | None:
        """None = geçersiz sorgu (çok kısa). Boş liste = sistemde tanımlı değil."""
        q = normalize(query)
        if len(q) < MIN_QUERY_LEN:
            return None
        res = []
        for a in self.allergens:
            for term in [a["name"], *a["aliases"]]:
                if (" " + q) in (" " + normalize(term)):  # kelime başı eşleşmesi
                    res.append(a["name"])
                    break
        return res


# --------------------------------------------------------------------------- senaryolar
SCENARIOS = [
    (
        "S01",
        "Gluten + Süt, switch açık",
        ["Gluten", "Süt"],
        True,
        "Çoklu seçim. Tükendi yemek listelenir ama rozet almaz.",
    ),
    (
        "S02",
        "Soya, switch kapalı",
        ["Soya"],
        False,
        "Yalnızca eser kaydı olan yemekler listelenir, rozet almaz, eser etiketi görünür.",
    ),
    ("S03", "Soya, switch açık", ["Soya"], True, "Eser kayıtlı yemekler de gizlenir."),
    (
        "S04",
        "Yumurta, switch kapalı",
        ["Yumurta"],
        False,
        "Eser etiketi: Penne Arabiata.",
    ),
    ("S05", "Yumurta, switch açık", ["Yumurta"], True, "Penne Arabiata gizlenir."),
    (
        "S06",
        "Sert kabuklu meyveler, switch kapalı",
        ["Sert kabuklu meyveler"],
        False,
        "Eser etiketi: Çikolatalı Sufle, Sıcak Çikolata. Baklava gizlenir (içerir).",
    ),
    (
        "S07",
        "Sert kabuklu meyveler, switch açık",
        ["Sert kabuklu meyveler"],
        True,
        "Eser etiketli yemekler de gizlenir.",
    ),
    (
        "S08",
        "Süt, switch kapalı",
        ["Süt"],
        False,
        "İçerir, eser'e baskındır: Köfte Burger'da ekmek Süt için eser, kaşar ise içerir kaydı taşır; yemek gizlenir.",
    ),
    (
        "S09",
        "Yer fıstığı, switch açık",
        ["Yer fıstığı"],
        True,
        "Yer fıstığı ve Antep fıstığı ayrı alerjenlerdir: Fıstıklı Baklava kalır.",
    ),
    (
        "S10",
        "Balık + Kabuklular + Yumuşakçalar, switch açık",
        ["Balık", "Kabuklular", "Yumuşakçalar"],
        True,
        "Deniz ürünleri.",
    ),
    (
        "S11",
        "Kereviz, switch açık (menüde hiçbir malzemede kullanılmayan alerjen)",
        ["Kereviz"],
        True,
        "Tüm menü 'Güvenli' görünür. Bu davranış bilinen sınırlamadır (veri yoksa risk görünmez); sorumluluk notu bunu karşılar.",
    ),
    (
        "S12",
        "11 alerjen birden, switch açık",
        [
            "Gluten",
            "Süt",
            "Yumurta",
            "Yer fıstığı",
            "Sert kabuklu meyveler",
            "Soya",
            "Balık",
            "Kabuklular",
            "Yumuşakçalar",
            "Hardal",
            "Susam",
        ],
        True,
        "Yalnızca alerjensiz yemekler kalır.",
    ),
]
NOFILTER = (
    "S13",
    "Alerjim YOK (filtre yok)",
    "GET /api/meals: tüm aktif yemekler, rozet ve eser etiketi yok (is_safe = null).",
)

SEARCH_CASES = [
    ("fistik", ["Yer fıstığı", "Sert kabuklu meyveler"]),
    ("FISTIK", ["Yer fıstığı", "Sert kabuklu meyveler"]),
    ("Fıstığı", ["Yer fıstığı", "Sert kabuklu meyveler"]),
    ("antep fıstığı", ["Sert kabuklu meyveler"]),
    ("laktoz", ["Süt"]),
    ("LAKTOZ", ["Süt"]),
    ("fındık", ["Sert kabuklu meyveler"]),
    ("FINDIK", ["Sert kabuklu meyveler"]),
    ("ıstakoz", ["Kabuklular"]),
    ("ISTAKOZ", ["Kabuklular"]),
    ("İNEK", ["Süt"]),
    ("çölyak", ["Gluten"]),
    ("colyak", ["Gluten"]),
    ("somon", ["Balık"]),
    ("balık", ["Balık"]),
    ("gl", ["Gluten"]),
    ("yum", ["Yumurta", "Yumuşakçalar"]),
    ("tahin", ["Susam"]),
    ("sülfit", ["Sülfitler"]),
    ("lupin", ["Acı bakla"]),
    ("  fıstık  ", ["Yer fıstığı", "Sert kabuklu meyveler"]),
    ("ejder meyvesi", []),
    ("kiwi", []),
    ("k", None),
    ("un", ["Gluten"]),
    ("ekmek", ["Gluten"]),
    ("kuruyemiş", ["Yer fıstığı", "Sert kabuklu meyveler"]),
    ("deniz", ["Kabuklular", "Yumuşakçalar"]),
    ("termiye", ["Acı bakla"]),
]


# --------------------------------------------------------------------------- yardımcılar
def price_text(p) -> str:
    return f"{int(p)} TL" if float(p).is_integer() else f"{p:.2f} TL"


def derived_text(d: dict[str, str]) -> str:
    c = [a for a, r in d.items() if r == "contains"]
    t = [a for a, r in d.items() if r == "trace"]
    parts = []
    parts.append("İçerir: " + (", ".join(c) if c else "yok"))
    if t:
        parts.append("Eser: " + ", ".join(t))
    return " · ".join(parts)


def row_label(r: dict) -> str:
    parts = []
    if r["is_safe"]:
        parts.append("✓ Güvenli")
    if r["trace_allergens"]:
        parts.append("Eser miktarda içerebilir: " + ", ".join(r["trace_allergens"]))
    if not r["is_available"]:
        parts.append("Tükendi (gri, rozetsiz)")
    return "; ".join(parts) if parts else "Etiket yok"


def table(headers: list[str], rows: list[list[str]]) -> str:
    out = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "/") for c in r) + " |")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- üretim
def build_a1(ref: dict) -> str:
    verified = set(ref["_meta"]["verified_numbers"])
    rows = []
    for i, a in enumerate(ref["allergens"], start=1):
        rows.append(
            [
                str(i),
                a["name"],
                a["official_name"],
                ", ".join(a["aliases"]),
                "Bakanlık sayfasında doğrulandı"
                if i in verified
                else "Resmî Gazete ile doğrulanacak",
            ]
        )
    return (
        GENERATED + "# Ek A.1: Alerjen referans listesi (14 yönetmelik alerjeni)\n\n"
        "Kaynak: Türk Gıda Kodeksi Gıda Etiketleme ve Tüketicileri Bilgilendirme Yönetmeliği "
        "(26/1/2017 tarihli ve 29960 Mükerrer sayılı Resmî Gazete), Ek-1.\n\n"
        "Seed: `seed/reference.json`. Sıra numarası yönetmelik listesindeki sıradır; uygulamada alerjenler bu sırayla "
        "(`id` sırası) listelenir. Eş anlamlılar müşterinin arama kutusuna yazabileceği terimlerdir.\n\n"
        + table(
            ["No", "Ad (arayüz)", "Yönetmelikteki ifade", "Eş anlamlılar", "Doğrulama"],
            rows,
        )
    )


def build_a2(m: Model) -> str:
    ing_rows = []
    for i in m.ing.values():
        contains = [
            r["allergen"] for r in i.get("allergens", []) if r["risk"] == "contains"
        ]
        trace = [r["allergen"] for r in i.get("allergens", []) if r["risk"] == "trace"]
        ing_rows.append(
            [
                i["name"],
                ", ".join(contains) or "-",
                ", ".join(trace) or "-",
                "Evet" if i.get("no_allergen_declared") else "Hayır",
            ]
        )
    meal_rows = []
    for k, ml in enumerate(m.meals, start=1):
        meal_rows.append(
            [
                str(k),
                ml["category"],
                ml["name"],
                price_text(ml["price"]),
                "Stokta" if ml["is_available"] else "Tükendi",
                ", ".join(ml["ingredients"]),
                derived_text(m.derive(ml)),
            ]
        )
    cat_rows = [[str(c["sort_order"]), c["name"]] for c in m.categories]
    return (
        GENERATED
        + "# Ek A.2: Demo verisi\n\nKaynak: `seed/demo.json`. Fiyatlar ve içerikler gösterim amaçlıdır. "
        "Yemeklerin alerjenleri malzemelerinden türetilir (içerir, eser'e baskındır).\n\n"
        "## Kategoriler\n\n"
        + table(["Sıra", "Ad"], cat_rows)
        + "\n## Malzemeler\n\n"
        + table(["Malzeme", "İçerir", "Eser miktar", "Alerjen içermez onayı"], ing_rows)
        + f"\n## Yemekler ({len(m.meals)})\n\n"
        + table(
            [
                "No",
                "Kategori",
                "Yemek",
                "Fiyat",
                "Stok",
                "Malzemeler",
                "Türetilen alerjenler",
            ],
            meal_rows,
        )
    )


def build_a3(m: Model) -> tuple[str, dict, dict]:
    md = [
        GENERATED + "# Ek A.3: Beklenen filtre ve arama sonuçları\n\n",
        (
            "Bu sonuçlar `seed/demo.json` üzerinden, uygulama kodundan bağımsız `scripts/reference_filter.py` ile hesaplanmıştır. "
            "Otomatik testler (TC-FLT) uygulamanın sonucunu bu dosyadaki (`tests/expected/*.json`) sonuçlarla karşılaştırır; "
            "sunum demosu da bu senaryoları izler.\n\n"
        ),
        "## Kurallar\n\n",
        (
            "- Seçilen alerjenlerden birini **içerir** olarak taşıyan yemek gizlenir.\n"
            "- Switch **açıkken** seçilen alerjenlerden birini **eser** olarak taşıyan yemek de gizlenir.\n"
            '- Switch **kapalıyken** eser kayıtlı yemek listelenir, "Eser miktarda içerebilir: …" etiketi alır ve rozet almaz. '
            "Etiket yalnızca **seçilen** alerjenleri gösterir.\n"
            "- Aynı alerjen için hem içerir hem eser kaydı varsa **içerir** geçerlidir.\n"
            '- "✓ Güvenli" rozeti yalnızca filtre aktifken, yemek elenmediyse, seçilen alerjenler için eser kaydı yoksa ve yemek stoktaysa verilir.\n'
            "- Tükendi yemek listelenir (gri) ve rozet almaz.\n"
            "- Sıralama: kategori sırası, sonra ekleme sırası (`id`).\n"
        ),
    ]
    scen_json = []
    for sid, title, sel, hide, purpose in SCENARIOS:
        res = m.filter(sel, hide)
        md.append(f"\n## {sid}: {title}\n")
        md.append(
            f"- Seçim: {', '.join(sel)}\n- Eser miktar switch'i: {'açık (gizle)' if hide else 'kapalı (göster)'}\n"
            f"- İstek: `POST /api/meals/filter`\n- Amaç: {purpose}\n- Beklenen: **{len(res)} yemek**, "
            f"{sum(1 for r in res if r['is_safe'])} tanesinde Güvenli rozeti\n\n"
        )
        md.append(
            table(
                ["Sıra", "Yemek", "Kategori", "Rozet / etiket"],
                [
                    [str(k), r["name"], r["category"], row_label(r)]
                    for k, r in enumerate(res, start=1)
                ],
            )
        )
        scen_json.append(
            {
                "id": sid,
                "title": title,
                "endpoint": "POST /api/meals/filter",
                "allergens": sel,
                "hide_trace": hide,
                "expected": res,
            }
        )
    nid, ntitle, npurpose = NOFILTER
    nres = m.unfiltered()
    md.append(
        f"\n## {nid}: {ntitle}\n\n- İstek: `GET /api/meals`\n- Amaç: {npurpose}\n- Beklenen: **{len(nres)} yemek**\n\n"
    )
    md.append(
        table(
            ["Sıra", "Yemek", "Kategori", "Rozet / etiket"],
            [
                [str(k), r["name"], r["category"], row_label(r)]
                for k, r in enumerate(nres, start=1)
            ],
        )
    )
    scen_json.append(
        {
            "id": nid,
            "title": ntitle,
            "endpoint": "GET /api/meals",
            "allergens": None,
            "hide_trace": None,
            "expected": nres,
        }
    )

    md.append(
        "\n## Alerjen arama (`POST /api/allergens/search`)\n\n"
        "Normalizasyon: küçük harf, İ/I/ı düzeltmesi, ş/ğ/ü/ö/ç/â eşitlemesi, kelime başı eşleşmesi, en az "
        f'{MIN_QUERY_LEN} karakter. Boş sonuç "Bu alerjen sistemde tanımlı değildir. Lütfen personele danışın." '
        "mesajını tetikler.\n\n"
    )
    search_rows, search_json = [], []
    for k, (q, expected) in enumerate(SEARCH_CASES, start=1):
        got = m.search(q)
        if got != expected:
            raise AssertionError(
                f"Arama beklentisi tutmuyor: {q!r} -> {got!r}, beklenen {expected!r}"
            )
        cid = f"T-SRC-{k:02d}"
        shown = (
            "geçersiz (çok kısa), 422"
            if expected is None
            else (", ".join(expected) if expected else "yok (tanımlı değil)")
        )
        search_rows.append([cid, repr(q), shown])
        search_json.append(
            {
                "id": cid,
                "query": q,
                "expected": "INVALID" if expected is None else expected,
            }
        )
    md.append(table(["ID", "Sorgu", "Beklenen alerjenler"], search_rows))

    md.append(
        "\n## Notlar\n\n"
        "1. **Boş sonuç bu demo veriyle üretilemez.** Alerjensiz yemekler (ör. Izgara Tavuk Salata) hangi alerjen seçilirse seçilsin kalır. "
        '"Seçimlerinize uygun yemek bulunamadı" durumu testte, tek yemekli ayrı bir test verisiyle denenir; sunumda ekran görüntüsü kullanılır.\n'
        '2. **S11** menüde kullanılmayan bir alerjenin tüm menüyü "Güvenli" gösterdiğini belgeler. Bu, işletme verisine bağlı çalışan bir sistemin '
        "doğal sınırıdır ve sorumluluk notuyla karşılanır.\n"
        "3. **S08** içerir/eser önceliğini sınar. **S01** çoklu seçimi ve Tükendi davranışını sınar.\n"
    )
    return "".join(md), {"scenarios": scen_json}, {"cases": search_json}


def jdump(obj: dict, meta: dict) -> str:
    return json.dumps({"_meta": meta, **obj}, ensure_ascii=False, indent=2) + "\n"


def outputs(ref: dict, demo: dict) -> dict[Path, str]:
    m = Model(ref, demo)
    a3_md, scen, srch = build_a3(m)
    meta = {
        "generated_by": "scripts/reference_filter.py",
        "source": "seed/reference.json + seed/demo.json",
        "warning": "Elle düzenlemeyin.",
    }
    return {
        DOCS / "ek_a1_alerjenler.md": build_a1(ref),
        DOCS / "ek_a2_demo_veri.md": build_a2(m),
        DOCS / "ek_a3_beklenen_sonuclar.md": a3_md,
        EXPECTED / "filter_expected.json": jdump(scen, meta),
        EXPECTED / "search_expected.json": jdump(srch, meta),
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--check",
        action="store_true",
        help="Üretilen dosyalar diskteki ile aynı mı kontrol et",
    )
    args = ap.parse_args()

    ref, demo = load()
    validate(ref, demo)
    files = outputs(ref, demo)

    if args.check:
        bad = [
            p
            for p, text in files.items()
            if not p.exists() or p.read_text(encoding="utf-8") != text
        ]
        if bad:
            print(
                "Güncel değil (betiği çalıştırıp dosyaları commit edin):",
                file=sys.stderr,
            )
            for p in bad:
                print(" -", p.relative_to(ROOT), file=sys.stderr)
            return 1
        print("TAMAM: seed doğrulandı, Ek A ve beklenen sonuç dosyaları güncel.")
        return 0

    for p, text in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
        print("yazıldı:", p.relative_to(ROOT))
    print(
        f"TAMAM: {len(ref['allergens'])} alerjen, {len(demo['ingredients'])} malzeme, {len(demo['meals'])} yemek, "
        f"{len(SCENARIOS) + 1} filtre senaryosu, {len(SEARCH_CASES)} arama testi."
    )
    return 0


if __name__ == "__main__":
    # Çıktı bir dosyaya yönlendirilince Windows kod sayfası (ör. cp1256) Türkçe
    # harfleri yazamaz; çıktı her ortamda UTF-8 olsun.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
