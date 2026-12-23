from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.main import create_app
from app.models import Transaction, User
from app.pluggy.client import PluggyClient, get_pluggy_client
from app.pluggy.sync import register_item
from tests.conftest import login_as
from tests.fake_pluggy import ITEM_ID, FakePluggy


def _register(client: TestClient) -> dict[str, Any]:
    response = client.post("/api/pluggy/items", json={"pluggy_item_id": ITEM_ID})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def test_should_issue_connect_token(logged_client: TestClient) -> None:
    get_settings().pluggy_include_sandbox = True

    response = logged_client.post("/api/pluggy/connect-token", json={})

    assert response.json() == {"access_token": "connect-token", "include_sandbox": True}


def test_should_register_item_and_list_it(logged_client: TestClient) -> None:
    created = _register(logged_client)

    listed = logged_client.get("/api/pluggy/items").json()

    assert created["created"] == 4
    assert [item["connector_name"] for item in listed] == ["Nubank"]
    assert {account["type"] for account in listed[0]["accounts"]} == {"BANK", "CREDIT"}


def test_should_answer_404_for_item_unknown_to_pluggy(logged_client: TestClient) -> None:
    response = logged_client.post(
        "/api/pluggy/items",
        json={"pluggy_item_id": "00000000-0000-0000-0000-000000000000"},
    )

    assert response.status_code == 404


def test_should_reject_malformed_item_id(logged_client: TestClient) -> None:
    response = logged_client.post("/api/pluggy/items", json={"pluggy_item_id": "../../admin"})

    assert response.status_code == 422


def test_should_answer_502_when_pluggy_fails(
    logged_client: TestClient,
    fake_pluggy: FakePluggy,
) -> None:
    fake_pluggy.fail_status = 500

    response = logged_client.post("/api/pluggy/items", json={"pluggy_item_id": ITEM_ID})

    assert response.status_code == 502


def test_should_sync_item_on_demand(logged_client: TestClient) -> None:
    item_id = _register(logged_client)["item"]["id"]

    response = logged_client.post(f"/api/pluggy/items/{item_id}/sync")

    assert response.status_code == 200
    assert response.json()["item"]["last_synced_at"] is not None


def test_should_revoke_and_delete_item_with_its_data(
    logged_client: TestClient,
    session: Session,
    fake_pluggy: FakePluggy,
) -> None:
    item_id = _register(logged_client)["item"]["id"]

    response = logged_client.delete(f"/api/pluggy/items/{item_id}")

    assert response.status_code == 204
    assert fake_pluggy.deleted_items == [ITEM_ID]
    assert session.scalar(select(func.count()).select_from(Transaction)) == 0


def test_should_isolate_items_between_users(
    client: TestClient,
    session: Session,
    pluggy: PluggyClient,
    user: User,
    other_user: User,
) -> None:
    foreign_item, _ = register_item(session, pluggy, other_user, ITEM_ID)
    login_as(client, user)

    listed = client.get("/api/pluggy/items").json()
    token = client.post("/api/pluggy/connect-token", json={"item_id": foreign_item.id})
    sync = client.post(f"/api/pluggy/items/{foreign_item.id}/sync")
    delete = client.delete(f"/api/pluggy/items/{foreign_item.id}")
    register = client.post("/api/pluggy/items", json={"pluggy_item_id": ITEM_ID})

    assert listed == []
    assert token.status_code == sync.status_code == delete.status_code == 404
    assert register.status_code == 409


def test_should_answer_503_when_pluggy_is_not_configured(
    session: Session,
    user: User,
) -> None:
    from app.db import get_session

    get_settings().pluggy_client_id = ""
    get_pluggy_client.cache_clear()
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app, headers={"X-Requested-With": "lumen"}) as client:
        login_as(client, user)
        response = client.post("/api/pluggy/connect-token", json={})

    assert response.status_code == 503


def test_should_show_balances_and_account_on_transactions(logged_client: TestClient) -> None:
    _register(logged_client)

    balances = logged_client.get("/api/dashboard").json()["balances"]
    first = logged_client.get("/api/transactions", params={"q": "ifood"}).json()["items"][0]

    assert balances == {"accounts": "4218.37", "credit_cards_open": "2364.90", "accounts_count": 2}
    assert first["account"]["type"] == "CREDIT"
