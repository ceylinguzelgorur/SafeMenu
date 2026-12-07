"""normalize (KARARLAR §6)."""

import pytest

from app.services.normalization import normalize


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        # Büyük İ / I: Python'un lower()'ı "İ" için birleşik nokta (i̇) üretir; elle çevrilir
        ("İstanbul", "istanbul"),
        ("ISPANAK", "ispanak"),
        ("IŞIK", "isik"),
        ("İÇLİ KÖFTE", "icli kofte"),
        # Türkçe karakterler
        ("Süt Ürünleri", "sut urunleri"),
        ("Yer fıstığı", "yer fistigi"),
        ("Çikolata", "cikolata"),
        ("ŞEKER", "seker"),
        ("Dağ Çileği", "dag cilegi"),
        ("Kâse", "kase"),
        # Boşluklar
        ("  Yer   fıstığı  ", "yer fistigi"),
        ("Sert\tkabuklu\nmeyveler", "sert kabuklu meyveler"),
        ("", ""),
        ("   ", ""),
        # Zaten normalize olan değer değişmez
        ("sut urunleri", "sut urunleri"),
        # Kapsam dışı karakterler olduğu gibi kalır (yalnızca kuraldaki harfler çevrilir)
        ("Dana Biftek & Pilav", "dana biftek & pilav"),
    ],
)
def test_normalize(raw, expected):
    assert normalize(raw) == expected


def test_birlesik_nokta_uretmez():
    assert "̇" not in normalize("İİİ")


def test_idempotent():
    for raw in ("İÇLİ KÖFTE", "  Süt   Ürünleri ", "Kâse"):
        once = normalize(raw)
        assert normalize(once) == once


def test_buyuk_kucuk_ve_turkce_varyantlar_ayni_anahtari_verir():
    variants = ["Tatlılar", "TATLILAR", "tatlilar", " Tatlılar ", "TATLİLAR"]
    assert {normalize(v) for v in variants} == {"tatlilar"}
