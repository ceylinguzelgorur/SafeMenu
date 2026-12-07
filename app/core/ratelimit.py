"""Giriş hız sınırı (KARARLAR §9, NFR-S4). Yalnızca giriş uç noktasında kullanılır.

İki pencere üst üste uygulanır: kısa pencere (dakikada 5) art arda denemeyi durdurur,
uzun pencere (saatte 20) ısrar eden denemede bekleme süresini dakikalardan saate çıkarır
(artan gecikme). Hesap kilitlenmez: sınır e-postaya değil istemci adresine bağlıdır.
Aşıldığında 429 TOO_MANY_REQUESTS döner (app/core/errors.py).
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

LOGIN_LIMIT = "5/minute;20/hour"

# Sayaçlar bellekte tutulur (tek süreç, demo kapsamı); uygulama yeniden başlayınca sıfırlanır.
limiter = Limiter(key_func=get_remote_address)
