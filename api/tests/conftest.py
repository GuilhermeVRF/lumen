"""Test fixtures backed by a real Postgres database (``lumen_test`` on the dev container).

Each test runs inside a transaction that is rolled back afterwards, so tests never
see each other's rows. Override the URL with ``LUMEN_TEST_DATABASE_URL``.
"""

import os
from collections.abc import Iterator
from pathlib import Path

TEST_DATABASE_URL = os.environ.get(
    "LUMEN_TEST_DATABASE_URL",
    "postgresql+psycopg://lumen:lumen@localhost:5433/lumen_test",
)
os.environ["LUMEN_DATABASE_URL"] = TEST_DATABASE_URL

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Connection, create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.csrf import CSRF_HEADER, CSRF_HEADER_VALUE  # noqa: E402
from app.db import get_engine, get_session, get_session_factory  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import User  # noqa: E402
from app.services.login_throttle import login_throttle  # noqa: E402
from app.services.users import create_user  # noqa: E402

TEST_PASSWORD = "correct horse battery"
API_ROOT = Path(__file__).resolve().parents[1]

get_settings.cache_clear()
get_engine.cache_clear()
get_session_factory.cache_clear()


@pytest.fixture(scope="session")
def migrated_database() -> None:
    """Create ``lumen_test`` if needed and rebuild its schema with every migration."""
    _ensure_database_exists()
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "alembic"))
    command.downgrade(config, "base")
    command.upgrade(config, "head")


@pytest.fixture
def connection(migrated_database: None) -> Iterator[Connection]:
    """A connection whose outer transaction is rolled back after the test."""
    with get_engine().connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()


@pytest.fixture
def session(connection: Connection) -> Iterator[Session]:
    """ORM session where ``commit()`` only releases a savepoint inside the test transaction."""
    with Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    ) as session:
        yield session


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    """API client that sends the CSRF header like the real front end does."""
    login_throttle.clear()
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app, headers={CSRF_HEADER: CSRF_HEADER_VALUE}) as test_client:
        yield test_client


@pytest.fixture
def user(session: Session) -> User:
    """The Lumen owner, with default categories."""
    return create_user(
        session, email="guilherme@example.com", name="Guilherme", password=TEST_PASSWORD
    )


@pytest.fixture
def other_user(session: Session) -> User:
    """A second account, used to prove data isolation."""
    return create_user(session, email="intruso@example.com", name="Intruso", password=TEST_PASSWORD)


@pytest.fixture
def logged_client(client: TestClient, user: User) -> TestClient:
    """``client`` with an active session for ``user``."""
    response = client.post("/api/auth/login", json={"email": user.email, "password": TEST_PASSWORD})
    assert response.status_code == 200
    return client


def login_as(client: TestClient, user: User) -> None:
    """Switch ``client``'s session to ``user``."""
    response = client.post("/api/auth/login", json={"email": user.email, "password": TEST_PASSWORD})
    assert response.status_code == 200


def _ensure_database_exists() -> None:
    url = make_url(TEST_DATABASE_URL)
    admin_engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as admin:
        exists = admin.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": url.database},
        )
        if not exists:
            admin.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin_engine.dispose()
