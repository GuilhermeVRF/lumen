from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    CategoryBudget,
    Direction,
    Frequency,
    PlannedEntry,
    PlannedPayment,
    User,
)
from app.services.dashboard import build_dashboard
from app.services.periods import month_period
from app.services.planning import (
    OccurrenceStatus,
    auto_reconcile,
    budgets_for,
    occurrences_in,
)
from tests.conftest import login_as
from tests.factories import add_transaction, category_named

DECEMBER = date(2026, 12, 1)
TODAY = date(2026, 12, 10)


def _entry(
    session: Session,
    user: User,
    name: str,
    amount: str,
    *,
    day: int,
    category: str | None = None,
    direction: Direction = Direction.OUT,
    frequency: Frequency = Frequency.MONTHLY,
    count: int | None = None,
) -> PlannedEntry:
    entry = PlannedEntry(
        user_id=user.id,
        name=name,
        amount=Decimal(amount),
        direction=direction,
        category_id=category_named(session, user, category).id if category else None,
        start_date=date(2026, 9, day),
        frequency=frequency,
        count=count,
    )
    session.add(entry)
    session.flush()
    return entry


def _statuses(session: Session, user: User) -> dict[str, OccurrenceStatus]:
    items = occurrences_in(session, user.id, month_period(DECEMBER), TODAY)
    return {item.entry.name: item.status for item in items}


def test_should_classify_occurrences_of_the_month(session: Session, user: User) -> None:
    rent = _entry(session, user, "Aluguel", "2200", day=1, category="Moradia")
    _entry(session, user, "Condomínio", "480", day=2, category="Moradia")
    _entry(session, user, "IPTU", "142.30", day=8, category="Moradia")
    _entry(session, user, "Internet", "119.90", day=15, category="Contas da casa")
    session.add(PlannedPayment(user_id=user.id, planned_entry_id=rent.id, occurrence_date=DECEMBER))
    add_transaction(
        session,
        user,
        on=date(2026, 12, 2),
        amount="480",
        description="BOLETO COND",
        category=category_named(session, user, "Moradia"),
    )

    assert _statuses(session, user) == {
        "Aluguel": OccurrenceStatus.PAID,
        "Condomínio": OccurrenceStatus.SUGGESTED,
        "IPTU": OccurrenceStatus.LATE,
        "Internet": OccurrenceStatus.OPEN,
    }


@pytest.mark.parametrize(
    ("amount", "day", "category", "is_transfer", "expected"),
    [
        ("490", 4, "Moradia", False, OccurrenceStatus.SUGGESTED),
        ("510", 2, "Moradia", False, OccurrenceStatus.LATE),
        ("480", 8, "Moradia", False, OccurrenceStatus.LATE),
        ("480", 2, "Lazer", False, OccurrenceStatus.LATE),
        ("480", 2, None, False, OccurrenceStatus.SUGGESTED),
        ("480", 2, "Moradia", True, OccurrenceStatus.LATE),
    ],
    ids=[
        "2% more and 2 days later",
        "over 5% more",
        "6 days later",
        "other category",
        "uncategorized still matches",
        "transfers never pay bills",
    ],
)
def test_should_suggest_only_close_transactions(
    session: Session,
    user: User,
    amount: str,
    day: int,
    category: str | None,
    is_transfer: bool,
    expected: OccurrenceStatus,
) -> None:
    _entry(session, user, "Condomínio", "480", day=2, category="Moradia")
    add_transaction(
        session,
        user,
        on=date(2026, 12, day),
        amount=amount,
        category=category_named(session, user, category) if category else None,
        is_transfer=is_transfer,
    )

    assert _statuses(session, user)["Condomínio"] == expected


def test_should_not_suggest_the_same_transaction_twice(session: Session, user: User) -> None:
    _entry(session, user, "Academia", "99.90", day=15)
    _entry(session, user, "Streaming", "99.90", day=15)
    add_transaction(session, user, on=date(2026, 12, 15), amount="99.90")

    statuses = _statuses(session, user)

    assert sorted(statuses.values()) == sorted([OccurrenceStatus.SUGGESTED, OccurrenceStatus.OPEN])


def test_should_not_suggest_a_transaction_already_linked(session: Session, user: User) -> None:
    rent = _entry(session, user, "Aluguel", "2200", day=1)
    transaction = add_transaction(session, user, on=date(2026, 11, 1), amount="2200")
    session.add(
        PlannedPayment(
            user_id=user.id,
            planned_entry_id=rent.id,
            occurrence_date=date(2026, 11, 1),
            transaction_id=transaction.id,
        )
    )
    session.flush()

    items = occurrences_in(session, user.id, month_period(DECEMBER), TODAY)

    assert items[0].suggestions == []


def _paid_by(session: Session, user: User) -> dict[tuple[str, date], int | None]:
    payments = session.scalars(select(PlannedPayment).where(PlannedPayment.user_id == user.id))
    names = {entry.id: entry.name for entry in session.scalars(select(PlannedEntry))}
    return {
        (names[payment.planned_entry_id], payment.occurrence_date): payment.transaction_id
        for payment in payments
    }


def test_should_auto_reconcile_an_unambiguous_payment(session: Session, user: User) -> None:
    _entry(session, user, "Claude", "110", day=10, category="Assinaturas")
    charge = add_transaction(
        session,
        user,
        on=date(2026, 12, 8),
        amount="110",
        category=category_named(session, user, "Assinaturas"),
    )

    auto_reconcile(session, user.id, TODAY)

    assert _paid_by(session, user) == {("Claude", date(2026, 12, 10)): charge.id}


def test_should_auto_reconcile_each_week_with_its_closest_payment(
    session: Session, user: User
) -> None:
    _entry(session, user, "Terapia", "170", day=4, frequency=Frequency.WEEKLY)
    first = add_transaction(session, user, on=date(2026, 12, 2), amount="170")
    second = add_transaction(session, user, on=date(2026, 12, 9), amount="170")

    auto_reconcile(session, user.id, TODAY)

    paid = _paid_by(session, user)
    assert paid[("Terapia", date(2026, 12, 4))] == first.id
    assert paid[("Terapia", date(2026, 12, 11))] == second.id


def test_should_leave_a_tie_for_the_user(session: Session, user: User) -> None:
    _entry(session, user, "Academia", "99.90", day=8)
    _entry(session, user, "Streaming", "99.90", day=8)
    add_transaction(session, user, on=date(2026, 12, 8), amount="99.90")

    auto_reconcile(session, user.id, TODAY)

    assert _paid_by(session, user) == {}


def test_should_not_auto_reconcile_with_a_future_transaction(session: Session, user: User) -> None:
    _entry(session, user, "Parcela", "83.99", day=12)
    add_transaction(session, user, on=date(2026, 12, 12), amount="83.99")

    auto_reconcile(session, user.id, TODAY)

    assert _paid_by(session, user) == {}


def test_should_keep_occurrences_already_paid_by_hand(session: Session, user: User) -> None:
    rent = _entry(session, user, "Aluguel", "2200", day=5)
    session.add(
        PlannedPayment(user_id=user.id, planned_entry_id=rent.id, occurrence_date=date(2026, 12, 5))
    )
    add_transaction(session, user, on=date(2026, 12, 5), amount="2200")

    auto_reconcile(session, user.id, TODAY)

    assert _paid_by(session, user)[("Aluguel", date(2026, 12, 5))] is None


def test_should_report_budget_spent_and_still_planned(session: Session, user: User) -> None:
    home = category_named(session, user, "Contas da casa")
    session.add(CategoryBudget(user_id=user.id, category_id=home.id, monthly_limit=Decimal("450")))
    _entry(session, user, "Internet", "119.90", day=15, category="Contas da casa")
    add_transaction(session, user, on=date(2026, 12, 9), amount="196.77", category=home)
    add_transaction(
        session,
        user,
        on=date(2026, 12, 9),
        amount="50",
        category=home,
        is_transfer=True,
    )

    [(budget, spent, planned)] = budgets_for(session, user.id, DECEMBER, TODAY)

    assert (budget.monthly_limit, spent, planned) == (
        Decimal("450.00"),
        Decimal("196.77"),
        Decimal("119.90"),
    )


def test_should_forecast_month_result_with_pending_planned_entries(
    session: Session,
    user: User,
) -> None:
    add_transaction(session, user, on=date(2026, 12, 5), amount="1000", direction=Direction.IN)
    _entry(session, user, "Freela", "500", day=20, direction=Direction.IN)
    _entry(session, user, "Seguro", "200", day=20)

    current = build_dashboard(session, user.id, DECEMBER, TODAY)
    closed = build_dashboard(session, user.id, DECEMBER, date(2027, 1, 5))

    assert current.result == Decimal("1000.00")
    assert current.forecast_result == Decimal("1300.00")
    assert [item.name for item in current.planned] == ["Freela", "Seguro"]
    assert closed.forecast_result == closed.result


def _create(client: TestClient, **payload: Any) -> dict[str, Any]:
    response = client.post("/api/planned-entries", json=payload)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def test_should_create_and_list_entries_with_next_occurrence(logged_client: TestClient) -> None:
    created = _create(
        logged_client,
        name="Seguro do carro",
        amount="189",
        start_date="2027-01-20",
        count=10,
    )

    listed = logged_client.get("/api/planned-entries").json()

    assert created["next_occurrence"] == "2027-01-20"
    assert [entry["name"] for entry in listed] == ["Seguro do carro"]


def test_should_reject_two_endings(logged_client: TestClient) -> None:
    response = logged_client.post(
        "/api/planned-entries",
        json={
            "name": "X",
            "amount": "10",
            "start_date": "2027-01-01",
            "count": 3,
            "until": "2027-12-01",
        },
    )
    created = _create(logged_client, name="Y", amount="10", start_date="2027-01-01", count=3)
    patch = logged_client.patch(
        f"/api/planned-entries/{created['id']}",
        json={"until": "2027-12-01"},
    )

    assert response.status_code == patch.status_code == 422


def test_should_reconcile_occurrence_with_transaction(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    entry = _create(logged_client, name="Aluguel", amount="2200", start_date="2026-09-01")
    other = _create(logged_client, name="Outro", amount="2200", start_date="2026-09-01")
    transaction = add_transaction(session, user, on=date(2026, 12, 1), amount="2200")
    session.commit()
    path = f"/api/planned-entries/{entry['id']}/occurrences/2026-12-01/payment"

    paid = logged_client.put(path, json={"transaction_id": transaction.id})
    month = logged_client.get("/api/planning", params={"month": "2026-12"}).json()
    reused = logged_client.put(
        f"/api/planned-entries/{other['id']}/occurrences/2026-12-01/payment",
        json={"transaction_id": transaction.id},
    )
    unpaid = logged_client.delete(path)

    rent = next(item for item in month["occurrences"] if item["name"] == "Aluguel")
    assert paid.status_code == 204
    assert rent["status"] == "paid"
    assert rent["payment"]["transaction"]["id"] == transaction.id
    assert month["totals"]["settled_expense"] == "2200.00"
    assert reused.status_code == 409
    assert unpaid.status_code == 204


def test_should_mark_paid_by_hand_only_on_real_due_dates(logged_client: TestClient) -> None:
    entry = _create(logged_client, name="IPTU", amount="142.30", start_date="2026-03-08", count=10)
    base = f"/api/planned-entries/{entry['id']}/occurrences"

    manual = logged_client.put(f"{base}/2026-12-08/payment", json={"transaction_id": None})
    not_due = logged_client.put(f"{base}/2026-12-09/payment", json={"transaction_id": None})

    assert manual.status_code == 204
    assert not_due.status_code == 404


def test_should_manage_budgets(logged_client: TestClient, session: Session, user: User) -> None:
    food = category_named(session, user, "Alimentação")

    saved = logged_client.put(f"/api/budgets/{food.id}", json={"monthly_limit": "1200"})
    listed = logged_client.get("/api/budgets").json()
    deleted = logged_client.delete(f"/api/budgets/{food.id}")

    assert saved.json()["monthly_limit"] == "1200.00"
    assert [budget["category"]["name"] for budget in listed] == ["Alimentação"]
    assert deleted.status_code == 204
    assert logged_client.get("/api/budgets").json() == []


def test_should_isolate_planning_between_users(
    client: TestClient,
    session: Session,
    user: User,
    other_user: User,
) -> None:
    login_as(client, other_user)
    foreign_entry = _create(client, name="Dele", amount="10", start_date="2026-12-01")
    foreign_transaction = add_transaction(session, other_user, on=date(2026, 12, 1), amount="10")
    session.commit()
    login_as(client, user)
    own_entry = _create(client, name="Meu", amount="10", start_date="2026-12-01")
    foreign_category = category_named(session, other_user, "Lazer")

    responses = [
        client.patch(f"/api/planned-entries/{foreign_entry['id']}", json={"name": "x"}),
        client.delete(f"/api/planned-entries/{foreign_entry['id']}"),
        client.put(
            f"/api/planned-entries/{own_entry['id']}/occurrences/2026-12-01/payment",
            json={"transaction_id": foreign_transaction.id},
        ),
        client.put(f"/api/budgets/{foreign_category.id}", json={"monthly_limit": "10"}),
    ]

    assert [entry["name"] for entry in client.get("/api/planned-entries").json()] == ["Meu"]
    assert [response.status_code for response in responses] == [404, 404, 404, 404]
