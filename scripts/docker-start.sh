#!/bin/sh
# api konteynerinin başlangıç sırası (KARARLAR §11, D5):
# db hazır (Compose healthcheck) -> alembic upgrade head -> referans seed -> uygulama.
# Demo verisi otomatik yüklenmez: docker compose exec api python -m app.seed demo
set -e

alembic upgrade head
python -m app.seed reference
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
