from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.csrf import CSRF_HEADER
from app.models import User
from app.security import create_session_token
from app.services.users import create_user
from tests.conftest import TEST_PASSWORD


def test_should_set_hardened_session_cookie_on_login(client: TestClient, user: User) -> None:
    response = client.post("/api/auth/login", json={"email": user.email, "password": TEST_PASSWORD})

    assert response.status_code == 200
    assert response.json() == {"id": user.id, "email": user.email, "name": "Guilherme"}
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "path=/api" in cookie
    assert "max-age" not in cookie


def test_should_persist_cookie_when_remember_is_set(client: TestClient, user: User) -> None:
    response = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": TEST_PASSWORD, "remember": True},
    )

    assert "max-age=2592000" in response.headers["set-cookie"].lower()


def test_should_accept_email_in_any_case(client: TestClient, user: User) -> None:
    response = client.post(
        "/api/auth/login",
        json={"email": "Guilherme@Example.com", "password": TEST_PASSWORD},
    )

    assert response.status_code == 200


def test_should_accept_special_use_domains(client: TestClient, session: Session) -> None:
    create_user(session, email="dev@lumen.test", name="Dev", password=TEST_PASSWORD)

    response = client.post(
        "/api/auth/login",
        json={"email": " dev@lumen.test ", "password": TEST_PASSWORD},
    )

    assert response.status_code == 200


def test_should_reject_wrong_password_and_unknown_email_alike(
    client: TestClient,
    user: User,
) -> None:
    wrong_password = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "not the password"},
    )
    unknown_email = client.post(
        "/api/auth/login",
        json={"email": "ninguem@example.com", "password": TEST_PASSWORD},
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_should_block_after_five_failed_attempts(client: TestClient, user: User) -> None:
    for _ in range(5):
        client.post("/api/auth/login", json={"email": user.email, "password": "wrong-password"})

    response = client.post("/api/auth/login", json={"email": user.email, "password": TEST_PASSWORD})

    assert response.status_code == 429


def test_should_return_current_user_with_valid_session(logged_client: TestClient) -> None:
    response = logged_client.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json()["email"] == "guilherme@example.com"


def test_should_answer_401_without_session(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401


def test_should_answer_401_with_expired_token(client: TestClient, user: User) -> None:
    client.cookies.set("lumen_session", create_session_token(user.id, timedelta(seconds=-1)))

    assert client.get("/api/auth/me").status_code == 401


def test_should_answer_401_with_forged_token(client: TestClient) -> None:
    client.cookies.set("lumen_session", "eyJhbGciOiJub25lIn0.eyJzdWIiOiIxIn0.")

    assert client.get("/api/auth/me").status_code == 401


def test_should_clear_cookie_on_logout(logged_client: TestClient) -> None:
    response = logged_client.post("/api/auth/logout")

    assert response.status_code == 204
    assert 'lumen_session=""' in response.headers["set-cookie"]


def test_should_reject_state_change_without_csrf_header(logged_client: TestClient) -> None:
    response = logged_client.post(
        "/api/categories",
        json={"name": "Pets", "color": "#123456"},
        headers={CSRF_HEADER: ""},
    )

    assert response.status_code == 403


def test_should_update_profile_name(logged_client: TestClient) -> None:
    response = logged_client.patch("/api/auth/me", json={"name": "  Gui  "})

    assert response.json()["name"] == "Gui"


def test_should_change_password_after_checking_current_one(
    logged_client: TestClient,
    user: User,
) -> None:
    wrong = logged_client.post(
        "/api/auth/me/password",
        json={"current_password": "nope", "new_password": "another long password"},
    )
    short = logged_client.post(
        "/api/auth/me/password",
        json={"current_password": TEST_PASSWORD, "new_password": "short"},
    )
    changed = logged_client.post(
        "/api/auth/me/password",
        json={"current_password": TEST_PASSWORD, "new_password": "another long password"},
    )
    old_login = logged_client.post(
        "/api/auth/login",
        json={"email": user.email, "password": TEST_PASSWORD},
    )
    new_login = logged_client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "another long password"},
    )

    assert (wrong.status_code, short.status_code, changed.status_code) == (400, 422, 204)
    assert (old_login.status_code, new_login.status_code) == (401, 200)
