"""Ad normalizasyonu (KARARLAR §6).

Kullanım: normalized_name alanları (benzersizlik) ve alerjen araması.
Kural sırası önemlidir:
  1. 'İ' -> 'i', 'I' -> 'ı'  (Python'un "İ".lower() birleşik nokta ürettiği için elle)
  2. küçük harf
  3. ı->i ş->s ğ->g ü->u ö->o ç->c â->a
  4. tüm boşluklar (sekme, satır sonu dahil) tek boşluk; baştaki/sondaki boşluk atılır
"""

import re

_TURKISH_UPPER = str.maketrans({"İ": "i", "I": "ı"})
_ASCII_FOLD = str.maketrans(
    {"ı": "i", "ş": "s", "ğ": "g", "ü": "u", "ö": "o", "ç": "c", "â": "a"}
)
_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    folded = text.translate(_TURKISH_UPPER).lower().translate(_ASCII_FOLD)
    return _WHITESPACE.sub(" ", folded).strip()
