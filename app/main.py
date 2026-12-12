"""SafeMenu uygulaması. Çalıştırma: uvicorn app.main:app --reload"""

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.core.headers import install_security_headers
from app.routers import allergens, auth, categories, ingredients, meals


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
    app.include_router(meals.public_router)
    app.include_router(meals.admin_router)
    app.include_router(ingredients.admin_router)
    return app


app = create_app()
