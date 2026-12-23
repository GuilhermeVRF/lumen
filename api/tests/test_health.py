from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.main import create_app


def _sqlite_session() -> Iterator[Session]:
    with Session(create_engine("sqlite://")) as session:
        yield session


class _BrokenSession:
    def execute(self, *_: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


def test_should_report_ok_when_database_answers() -> None:
    app = create_app()
    app.dependency_overrides[get_session] = _sqlite_session

    response = TestClient(app).get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_should_report_degraded_when_database_is_unreachable() -> None:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: _BrokenSession()

    response = TestClient(app).get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "degraded", "database": "unavailable"}


def test_should_hide_api_docs_in_production() -> None:
    settings = get_settings()
    settings.environment = "production"
    settings.secret_key = "a-real-secret"

    client = TestClient(create_app())

    assert client.get("/api/docs").status_code == 404
    assert client.get("/api/openapi.json").status_code == 404
