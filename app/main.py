"""SafeMenu uygulaması. Çalıştırma: uvicorn app.main:app --reload"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.routing import Match, Mount
from starlette.types import Scope

from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.core.headers import install_security_headers
from app.routers import allergens, audit_logs, auth, categories, ingredients, meals

STATIC_DIR = Path(__file__).resolve().parent / "static"


class FrontendMount(Mount):
    """Ön yüz dosyaları (W1-W8) aynı adresten sunulur (D5).

    Yalnızca GET/HEAD isteklerini üstlenir; diğer yöntemlerde eşleşmez, böylece API'nin
    404/405 davranışı (KARARLAR §7.1) değişmez: POST /api/yok 404, POST /health 405.
    """

    def matches(self, scope: Scope) -> tuple[Match, Scope]:
        if scope["type"] == "http" and scope["method"] not in ("GET", "HEAD"):
            return Match.NONE, {}
        return super().matches(scope)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="SafeMenu API",
        version="0.1.0",
        docs_url="/docs" if settings.enable_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.enable_docs else None,
    )
    install_error_handlers(app)
    install_security_headers(app)

    @app.get("/health", tags=["health"])
    def health() -> dict[str, bool]:
        return {"ok": True}

    app.include_router(auth.router)
    app.include_router(categories.public_router)
    app.include_router(categories.admin_router)
    app.include_router(allergens.public_router)
    app.include_router(allergens.admin_router)
    app.include_router(meals.public_router)
    app.include_router(meals.admin_router)
    app.include_router(ingredients.admin_router)
    app.include_router(audit_logs.admin_router)
    # API yollarından sonra eklenir; eşleşmeyen GET istekleri ön yüze düşer.
    app.router.routes.append(
        FrontendMount("/", app=StaticFiles(directory=STATIC_DIR, html=True))
    )
    return app


app = create_app()
