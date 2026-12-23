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

import httpx  # noqa: E402
import pytest  # noqa: E402
import respx  # noqa: E402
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
from app.pluggy.client import PluggyClient  # noqa: E402
from app.routers.pluggy import pluggy_client  # noqa: E402
from app.services.login_throttle import login_throttle  # noqa: E402
from app.services.users import create_user  # noqa: E402
from tests.fake_pluggy import BASE_URL, FakePluggy  # noqa: E402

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


@pytest.fixture(autouse=True)
def pluggy_settings() -> Iterator[None]:
    """Pluggy settings every test starts from; tests may change them on ``get_settings()``."""
    settings = get_settings()
    original = settings.model_copy()
    settings.pluggy_client_id = "client-id"
    settings.pluggy_client_secret = "client-secret"
    settings.pluggy_base_url = BASE_URL
    settings.pluggy_webhook_header_secret = "header-secret"
    settings.pluggy_webhook_signing_secret = ""
    yield
    for name in type(settings).model_fields:
        setattr(settings, name, getattr(original, name))


@pytest.fixture
def fake_pluggy() -> FakePluggy:
    """The fake Pluggy API, seeded with one Nubank item (checking account + card)."""
    fake = FakePluggy()
    fake.seed_default()
    return fake


@pytest.fixture
def pluggy(fake_pluggy: FakePluggy) -> PluggyClient:
    """A real ``PluggyClient`` whose HTTP calls are answered by ``fake_pluggy``."""
    router = respx.MockRouter(base_url=BASE_URL, assert_all_called=False)
    fake_pluggy.install(router)
    http = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(router.handler))
    return PluggyClient(
        base_url=BASE_URL,
        client_id="client-id",
        client_secret="client-secret",
        http=http,
    )


@pytest.fixture
def client(session: Session, pluggy: PluggyClient) -> Iterator[TestClient]:
    """API client that sends the CSRF header like the real front end does."""
    login_throttle.clear()
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[pluggy_client] = lambda: pluggy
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
