# SafeMenu api imajı (SDD §10.1, D5). Python sürümü KARARLAR §10 ile aynıdır.
FROM python:3.14.3-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
COPY seed ./seed
COPY scripts/docker-start.sh ./scripts/docker-start.sh

# Kök olmayan kullanıcı; .env imaja girmez, Compose çalışma anında verir.
RUN useradd --create-home --uid 10001 safemenu
USER safemenu

EXPOSE 8000
CMD ["sh", "scripts/docker-start.sh"]
