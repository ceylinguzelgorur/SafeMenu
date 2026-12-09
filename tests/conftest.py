"""Ortak test altyapısı.

Veritabanı gerektiren testler ayrı bir test veritabanında (<ana veritabanı>_test) çalışır;
yoksa otomatik oluşturulur. Şema her test oturumunda modellerden kurulur. Her test kendi
işleminde çalışır ve sonunda geri alınır; servisin commit'i yalnızca bir savepoint'i kapatır.
Veritabanına ulaşılamazsa bu testler atlanır (REQUIRE_DB=1 ise hata verir).
"""

import os
from collections.abc import Callable, Iterator
from functools import lru_cache

import bcrypt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.ratelimit import limiter
from app.core.security import SESSION_COOKIE, create_session_token
from app.db import Base, get_db
from app.models import Admin

ORIGIN = "http://localhost:8000"
# Yalnızca test veritabanında kullanılan sahte şifre (gerçek .env değeri okunmaz).
# tests/test_auth.py aynı değeri kullanır.
TEST_ADMIN_PASSWORD = "test-sifresi-12+"


@lru_cache
def _test_password_hash() -> str:
    # Düşük maliyet (rounds=4) yalnızca testleri hızlandırmak içindir.
    return bcrypt.hashpw(
        TEST_ADMIN_PASSWORD.encode(), bcrypt.gensalt(rounds=4)
    ).decode()


def _login_as(client: TestClient, admin: Admin) -> None:
    client.cookies.set(SESSION_COOKIE, create_session_token(admin))


@pytest.fixture(autouse=True)
def _reset_rate_limit() -> Iterator[None]:
    limiter.reset()
    yield
    limiter.reset()


def _test_database_url() -> str:
    url = make_url(get_settings().database_url)
    return url.set(database=f"{url.database}_test").render_as_string(
        hide_password=False
    )


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    try:
        url = make_url(_test_database_url())
        admin_url = url.set(database="postgres")
        bootstrap = create_engine(
            admin_url, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 3}
        )
        with bootstrap.connect() as conn:
            exists = conn.scalar(
                text("select 1 from pg_database where datname = :n"),
                {"n": url.database},
            )
            if not exists:
                conn.execute(text(f'create database "{url.database}"'))
        bootstrap.dispose()
    except Exception as exc:  # veritabanı yok ya da .env eksik
        if os.environ.get("REQUIRE_DB") == "1":
            raise
        pytest.skip(f"Test veritabanına ulaşılamadı ({type(exc).__name__})")

    eng = create_engine(url)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def connection(engine: Engine) -> Iterator[Connection]:
    with engine.connect() as conn:
        trans = conn.begin()
        yield conn
        trans.rollback()


@pytest.fixture
def db(connection: Connection) -> Iterator[Session]:
    with Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    ) as session:
        yield session


def _create_app():
    # Geç import: app.main import edilirken ayarlar okunur; .env'siz makinede
    # veritabanı gerektirmeyen testlerin toplanması bozulmasın.
    from app.main import create_app

    return create_app()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app = _create_app()
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app, headers={"Origin": ORIGIN}) as c:
        yield c


@pytest.fixture
def plain_client() -> Iterator[TestClient]:
    """Veritabanı gerektirmeyen uç noktalar için."""
    with TestClient(_create_app(), headers={"Origin": ORIGIN}) as c:
        yield c


@pytest.fixture
def make_admin(db: Session) -> Callable[..., Admin]:
    """Test şifresiyle (TEST_ADMIN_PASSWORD) admin oluşturur; varsayılan e-posta ADMIN_EMAIL."""

    def make(email: str | None = None, is_active: bool = True) -> Admin:
        admin = Admin(
            email=(email or get_settings().admin_email).lower(),
            password_hash=_test_password_hash(),
            is_active=is_active,
        )
        db.add(admin)
        db.commit()
        return admin

    return make


@pytest.fixture
def login_as() -> Callable[[TestClient, Admin], None]:
    """Giriş uç noktasını (ve hız sınırını) kullanmadan istemciye oturum çerezi koyar."""
    return _login_as
