"""Güvenlik başlıkları (KARARLAR §9)."""

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

CSP = (
    "default-src 'self'; img-src 'self' https: data:; "
    "script-src 'self'; frame-ancestors 'none'"
)
# Swagger arayüzü (yalnızca ENABLE_DOCS=true iken var) CDN'den script yükler; CSP'den muaf.
DOCS_PATHS = ("/docs", "/openapi.json")
NO_STORE_PREFIXES = ("/api/", "/health")


def install_security_headers(app: FastAPI) -> None:
    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        path = request.url.path
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if not path.startswith(DOCS_PATHS):
            response.headers["Content-Security-Policy"] = CSP
        if path.startswith(NO_STORE_PREFIXES):
            response.headers["Cache-Control"] = "no-store"
        else:
            # Ön yüz dosyaları: tarayıcı saklar ama her açılışta sorar (ETag, 304).
            # Başlık yokken güncellemeden sonra eski ekran görünüyordu (B3-5).
            response.headers["Cache-Control"] = "no-cache"
        return response
