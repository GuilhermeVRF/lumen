from datetime import date
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Transaction, TransactionSource, User
from app.pluggy.client import PluggyClient
from app.pluggy.sync import register_item
from tests.conftest import login_as
from tests.factories import add_transaction, category_named
from tests.fake_pluggy import ITEM_ID


def _create_rule(client: TestClient, **payload: Any) -> dict[str, Any]:
    response = client.post("/api/category-rules", json=payload)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def _category_of(client: TestClient, description: str) -> str | None:
    items = client.get("/api/transactions", params={"q": description}).json()["items"]
    category = items[0]["category"]
    return category["name"] if category else None


def test_should_preview_create_and_apply_a_rule(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    for description in ("UBER *TRIP 1", "Uber trip 2", "Padaria"):
        add_transaction(
            session,
            user,
            on=date(2026, 12, 1),
            amount="10",
            description=description,
            source=TransactionSource.PLUGGY,
        )
    session.commit()
    transport = category_named(session, user, "Transporte")

    preview = logged_client.get("/api/category-rules/preview", params={"pattern": "uber"}).json()
    saved = _create_rule(logged_client, pattern="uber", category_id=transport.id)

    assert preview == {"match_count": 2, "examples": ["UBER *TRIP 1", "Uber trip 2"]}
    assert saved["recategorized"] == 2
    assert saved["rule"]["match_count"] == 2
    assert _category_of(logged_client, "trip 2") == "Transporte"


def test_should_keep_manual_category_after_rules_change(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    transaction = add_transaction(
        session,
        user,
        on=date(2026, 12, 1),
        amount="10",
        description="UBER",
        source=TransactionSource.PLUGGY,
    )
    session.commit()
    leisure = category_named(session, user, "Lazer")
    transport = category_named(session, user, "Transporte")

    logged_client.patch(f"/api/transactions/{transaction.id}", json={"category_id": leisure.id})
    _create_rule(logged_client, pattern="uber", category_id=transport.id)
    logged_client.post("/api/transactions/recategorize")

    assert _category_of(logged_client, "UBER") == "Lazer"
    updated = logged_client.get("/api/transactions", params={"q": "UBER"}).json()["items"][0]
    assert updated["category_source"] == "user"


def test_should_lock_transfer_flag_edited_by_hand(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    transaction = add_transaction(
        session,
        user,
        on=date(2026, 12, 1),
        amount="10",
        source=TransactionSource.PLUGGY,
    )
    session.commit()

    response = logged_client.patch(
        f"/api/transactions/{transaction.id}",
        json={"is_transfer": True},
    )

    assert response.json()["transfer_locked"] is True


def test_should_categorize_manual_entry_without_category_by_rules(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    food = category_named(session, user, "Alimentação")
    _create_rule(logged_client, pattern="padaria", category_id=food.id)

    response = logged_client.post(
        "/api/transactions",
        json={
            "date": "2026-12-10",
            "description": "Padaria Estrela",
            "amount": "18.5",
            "direction": "out",
        },
    )

    assert response.json()["category"]["name"] == "Alimentação"
    assert response.json()["category_source"] == "rule"


def test_should_reorder_rules_and_reject_incomplete_order(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    first = _create_rule(
        logged_client,
        pattern="uber",
        category_id=category_named(session, user, "Lazer").id,
    )["rule"]["id"]
    second = _create_rule(
        logged_client,
        pattern="uber",
        category_id=category_named(session, user, "Transporte").id,
    )["rule"]["id"]

    reordered = logged_client.put("/api/category-rules/order", json={"rule_ids": [second, first]})
    incomplete = logged_client.put("/api/category-rules/order", json={"rule_ids": [second]})

    assert [rule["id"] for rule in reordered.json()] == [second, first]
    assert incomplete.status_code == 422


def test_should_update_and_delete_rule(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    rule_id = _create_rule(
        logged_client,
        pattern="uber",
        category_id=category_named(session, user, "Transporte").id,
    )["rule"]["id"]

    updated = logged_client.patch(f"/api/category-rules/{rule_id}", json={"is_active": False})
    deleted = logged_client.delete(f"/api/category-rules/{rule_id}")

    assert updated.json()["rule"]["is_active"] is False
    assert deleted.status_code == 204
    assert logged_client.get("/api/category-rules").json() == []


def test_should_list_and_override_pluggy_mappings(
    logged_client: TestClient,
    session: Session,
    pluggy: PluggyClient,
    user: User,
) -> None:
    register_item(session, pluggy, user, ITEM_ID)
    leisure = category_named(session, user, "Lazer")

    before = logged_client.get("/api/category-mappings").json()
    override = logged_client.put(
        "/api/category-mappings/07010000",
        json={"category_id": leisure.id},
    )
    after = logged_client.get("/api/category-mappings").json()
    reset = logged_client.delete("/api/category-mappings/07010000")

    assert before[0]["name"] == "Groceries"
    assert before[0]["category"]["name"] == "Alimentação"
    assert before[0]["is_custom"] is False
    assert override.json()["recategorized"] > 0
    assert after[0]["category"]["name"] == "Lazer"
    assert after[0]["is_custom"] is True
    assert reset.json()["recategorized"] > 0


def test_should_categorize_on_pluggy_import(
    session: Session,
    pluggy: PluggyClient,
    user: User,
) -> None:
    register_item(session, pluggy, user, ITEM_ID)

    rent = session.scalar(select(Transaction).where(Transaction.pluggy_transaction_id == "tx-rent"))

    assert rent is not None
    assert rent.category_id == category_named(session, user, "Alimentação").id


def test_should_isolate_rules_and_categories_between_users(
    client: TestClient,
    session: Session,
    user: User,
    other_user: User,
) -> None:
    login_as(client, other_user)
    foreign_rule = _create_rule(
        client,
        pattern="uber",
        category_id=category_named(session, other_user, "Lazer").id,
    )["rule"]["id"]
    login_as(client, user)

    listed = client.get("/api/category-rules").json()
    patch = client.patch(f"/api/category-rules/{foreign_rule}", json={"is_active": False})
    with_foreign_category = client.post(
        "/api/category-rules",
        json={"pattern": "uber", "category_id": category_named(session, other_user, "Lazer").id},
    )
    mapping = client.put(
        "/api/category-mappings/07010000",
        json={"category_id": category_named(session, other_user, "Lazer").id},
    )

    assert listed == []
    assert patch.status_code == with_foreign_category.status_code == mapping.status_code == 404
