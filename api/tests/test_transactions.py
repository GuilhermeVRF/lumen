from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Direction, TransactionSource, User
from tests.conftest import login_as
from tests.factories import add_account, add_transaction, category_named


def test_should_create_manual_transaction(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    food = category_named(session, user, "Alimentação")

    response = logged_client.post(
        "/api/transactions",
        json={
            "date": "2026-12-10",
            "description": "Padaria Estrela",
            "amount": "18.50",
            "direction": "out",
            "category_id": food.id,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["amount"] == "18.50"
    assert body["source"] == "manual"
    assert body["status"] == "posted"
    assert body["category"]["name"] == "Alimentação"


@pytest.mark.parametrize("amount", ["0", "-10", "12.345"])
def test_should_reject_invalid_amount(logged_client: TestClient, amount: str) -> None:
    response = logged_client.post(
        "/api/transactions",
        json={"date": "2026-12-10", "description": "X", "amount": amount, "direction": "out"},
    )

    assert response.status_code == 422


def test_should_reject_category_of_another_user(
    logged_client: TestClient,
    session: Session,
    other_user: User,
) -> None:
    foreign = category_named(session, other_user, "Lazer")

    response = logged_client.post(
        "/api/transactions",
        json={
            "date": "2026-12-10",
            "description": "X",
            "amount": "10",
            "direction": "out",
            "category_id": foreign.id,
        },
    )

    assert response.status_code == 404


def test_should_filter_by_month_direction_text_and_transfers(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    add_transaction(session, user, on=date(2026, 11, 30), amount="10", description="iFood nov")
    add_transaction(session, user, on=date(2026, 12, 6), amount="54.90", description="iFood")
    add_transaction(
        session,
        user,
        on=date(2026, 12, 5),
        amount="8500",
        direction=Direction.IN,
        description="Salário",
    )
    add_transaction(
        session,
        user,
        on=date(2026, 12, 5),
        amount="1980.12",
        description="Pagamento de fatura",
        is_transfer=True,
    )
    session.commit()

    def descriptions(**params: str) -> list[str]:
        response = logged_client.get("/api/transactions", params={"month": "2026-12", **params})
        return [item["description"] for item in response.json()["items"]]

    assert descriptions() == ["iFood", "Pagamento de fatura", "Salário"]
    assert descriptions(direction="in") == ["Salário"]
    assert descriptions(q="ifood") == ["iFood"]
    assert descriptions(transfers="exclude") == ["iFood", "Salário"]
    assert descriptions(transfers="only") == ["Pagamento de fatura"]


def test_should_treat_like_wildcards_in_search_literally(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    add_transaction(session, user, on=date(2026, 12, 1), amount="10", description="100% natural")
    add_transaction(session, user, on=date(2026, 12, 1), amount="10", description="Mercado")
    session.commit()

    response = logged_client.get("/api/transactions", params={"q": "%"})

    assert [item["description"] for item in response.json()["items"]] == ["100% natural"]


def test_should_page_through_results_without_gaps_or_repeats(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    for day in (1, 2, 2, 2, 3):
        add_transaction(session, user, on=date(2026, 12, day), amount="1")
    session.commit()

    seen: list[int] = []
    cursor: str | None = None
    while True:
        params = {"limit": "2"} | ({"cursor": cursor} if cursor else {})
        page = logged_client.get("/api/transactions", params=params).json()
        seen += [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break

    assert len(seen) == len(set(seen)) == 5


def test_should_reject_malformed_cursor(logged_client: TestClient) -> None:
    response = logged_client.get("/api/transactions", params={"cursor": "not-a-cursor"})

    assert response.status_code == 422


def test_should_only_allow_annotations_on_imported_transactions(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    imported = add_transaction(
        session,
        user,
        on=date(2026, 12, 3),
        amount="312.45",
        source=TransactionSource.PLUGGY,
    )
    session.commit()
    food = category_named(session, user, "Alimentação")

    amount_change = logged_client.patch(f"/api/transactions/{imported.id}", json={"amount": "1"})
    category_change = logged_client.patch(
        f"/api/transactions/{imported.id}",
        json={"category_id": food.id, "notes": "Compra do mês"},
    )

    assert amount_change.status_code == 422
    assert category_change.status_code == 200
    assert category_change.json()["category"]["name"] == "Alimentação"
    assert category_change.json()["notes"] == "Compra do mês"


def test_should_clear_category_when_set_to_null(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    food = category_named(session, user, "Alimentação")
    transaction = add_transaction(session, user, on=date(2026, 12, 3), amount="5", category=food)
    session.commit()

    response = logged_client.patch(
        f"/api/transactions/{transaction.id}", json={"category_id": None}
    )

    assert response.json()["category"] is None


def test_should_not_delete_imported_transactions(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    imported = add_transaction(
        session,
        user,
        on=date(2026, 12, 3),
        amount="5",
        source=TransactionSource.PLUGGY,
    )
    session.commit()

    assert logged_client.delete(f"/api/transactions/{imported.id}").status_code == 422


def test_should_isolate_transactions_between_users(
    client: TestClient,
    session: Session,
    user: User,
    other_user: User,
) -> None:
    foreign = add_transaction(session, other_user, on=date(2026, 12, 3), amount="99")
    session.commit()
    login_as(client, user)

    listed = client.get("/api/transactions").json()["items"]
    patch = client.patch(f"/api/transactions/{foreign.id}", json={"notes": "x"})
    delete = client.delete(f"/api/transactions/{foreign.id}")

    assert listed == []
    assert patch.status_code == delete.status_code == 404


def test_should_summarize_filtered_transactions(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    add_transaction(session, user, on=date(2026, 12, 6), amount="54.90", description="iFood")
    add_transaction(
        session,
        user,
        on=date(2026, 12, 5),
        amount="8500",
        direction=Direction.IN,
        description="Salário",
    )
    add_transaction(
        session,
        user,
        on=date(2026, 12, 5),
        amount="1980.12",
        description="Pagamento de fatura",
        is_transfer=True,
    )
    session.commit()

    summary = logged_client.get("/api/transactions/summary", params={"month": "2026-12"}).json()
    only_out = logged_client.get(
        "/api/transactions/summary",
        params={"month": "2026-12", "direction": "out"},
    ).json()

    assert summary == {"count": 3, "income": "8500.00", "expense": "54.90", "outside_totals": 1}
    assert only_out["count"] == 2


def test_should_filter_by_account_and_search_merchant(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    nubank = add_account(session, user, "nubank")
    add_transaction(
        session,
        user,
        on=date(2026, 12, 6),
        amount="54.90",
        description="IFD*XPTO",
        merchant="iFood",
        account=nubank,
    )
    add_transaction(session, user, on=date(2026, 12, 6), amount="10", description="Outra")
    session.commit()

    by_account = logged_client.get("/api/transactions", params={"account_id": nubank.id}).json()
    by_merchant = logged_client.get("/api/transactions", params={"q": "ifood"}).json()

    assert [item["description"] for item in by_account["items"]] == ["IFD*XPTO"]
    assert [item["description"] for item in by_merchant["items"]] == ["IFD*XPTO"]


def test_should_export_csv_for_spreadsheets(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    food = category_named(session, user, "Alimentação")
    add_transaction(
        session, user, on=date(2026, 12, 6), amount="54.90", description="iFood", category=food
    )
    add_transaction(
        session,
        user,
        on=date(2026, 12, 5),
        amount="8500",
        direction=Direction.IN,
        description="=HYPERLINK(evil)",
    )
    add_transaction(session, user, on=date(2026, 11, 30), amount="10", description="Novembro")
    session.commit()

    response = logged_client.get("/api/transactions/export.csv", params={"month": "2026-12"})

    lines = response.content.decode("utf-8-sig").splitlines()
    assert response.headers["content-type"].startswith("text/csv")
    assert "lumen-transacoes-2026-12.csv" in response.headers["content-disposition"]
    assert lines[0].startswith("Data;Descrição;")
    assert lines[1] == "06/12/2026;iFood;;Alimentação;Manual;Saída;-54,90;Não;Efetivada;"
    assert lines[2].startswith("05/12/2026;'=HYPERLINK(evil);")
    assert len(lines) == 3
