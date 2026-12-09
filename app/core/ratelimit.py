"""Giriş hız sınırı (KARARLAR §9, NFR-S4). Yalnızca giriş uç noktasında kullanılır.

İki pencere üst üste uygulanır: kısa pencere (dakikada 5) art arda denemeyi durdurur,
uzun pencere (saatte 20) ısrar eden denemede bekleme süresini dakikalardan saate çıkarır
(artan gecikme). Hesap kilitlenmez: sınır e-postaya değil istemci adresine bağlıdır.
Aşıldığında 429 TOO_MANY_REQUESTS ve Retry-After (saniye) döner (app/core/errors.py).
"""

import math
import time

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

LOGIN_LIMIT = "5/minute;20/hour"

# Sayaçlar bellekte tutulur (tek süreç, demo kapsamı); uygulama yeniden başlayınca sıfırlanır.
limiter = Limiter(key_func=get_remote_address)


def retry_after_seconds(request: Request) -> int:
    """Aşılan pencerenin sıfırlanmasına kalan saniye (en az 1), Retry-After için.

    slowapi aşılan sınırı request.state.view_rate_limit'e yazar; başlığı yalnızca
    kendi handler'ı eklediği için 429 yanıtında burada hesaplanır.
    """
    current = getattr(request.state, "view_rate_limit", None)
    if current is None:
        return 60
    reset_at, _ = limiter.limiter.get_window_stats(current[0], *current[1])
    return max(1, math.ceil(reset_at - time.time()))
