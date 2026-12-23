from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import User
from app.services.users import DEFAULT_CATEGORIES
from tests.conftest import login_as
from tests.factories import add_transaction, category_named


def test_should_seed_default_categories_for_new_user(logged_client: TestClient) -> None:
    names = {category["name"] for category in logged_client.get("/api/categories").json()}

    assert names == {name for name, _, _ in DEFAULT_CATEGORIES}


def test_should_create_category(logged_client: TestClient) -> None:
    response = logged_client.post(
        "/api/categories",
        json={"name": "  Pets ", "color": "#0EA5E9"},
    )

    assert response.status_code == 201
    assert response.json() | {"id": 0} == {
        "id": 0,
        "name": "Pets",
        "color": "#0EA5E9",
        "kind": "expense",
    }


def test_should_reject_duplicate_name(logged_client: TestClient) -> None:
    response = logged_client.post("/api/categories", json={"name": "Lazer", "color": "#000000"})

    assert response.status_code == 409


def test_should_reject_invalid_color(logged_client: TestClient) -> None:
    response = logged_client.post("/api/categories", json={"name": "Pets", "color": "blue"})

    assert response.status_code == 422


def test_should_update_category(logged_client: TestClient, session: Session, user: User) -> None:
    lazer = category_named(session, user, "Lazer")

    response = logged_client.patch(f"/api/categories/{lazer.id}", json={"color": "#FF0000"})

    assert response.status_code == 200
    assert response.json()["color"] == "#FF0000"
    assert response.json()["name"] == "Lazer"


def test_should_uncategorize_transactions_when_category_is_deleted(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    lazer = category_named(session, user, "Lazer")
    transaction = add_transaction(session, user, on=date(2026, 12, 1), amount="80", category=lazer)
    session.commit()

    response = logged_client.delete(f"/api/categories/{lazer.id}")

    assert response.status_code == 204
    session.refresh(transaction)
    assert transaction.category_id is None


def test_should_hide_other_users_categories(
    client: TestClient,
    session: Session,
    user: User,
    other_user: User,
) -> None:
    foreign = category_named(session, other_user, "Lazer")
    login_as(client, user)

    patch = client.patch(f"/api/categories/{foreign.id}", json={"name": "Hack"})
    delete = client.delete(f"/api/categories/{foreign.id}")

    assert patch.status_code == delete.status_code == 404
