from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Direction, User
from app.services.dashboard import build_dashboard
from tests.factories import add_transaction, category_named

DECEMBER = date(2026, 12, 1)
TODAY = date(2026, 12, 10)


def _seed_prototype_month(session: Session, user: User) -> None:
    """A trimmed version of the prototype's December, plus November for comparison."""
    housing = category_named(session, user, "Moradia")
    food = category_named(session, user, "Alimentação")
    income = category_named(session, user, "Receitas")
    add_transaction(session, user, on=date(2026, 12, 1), amount="2200", category=housing)
    add_transaction(
        session,
        user,
        on=date(2026, 12, 5),
        amount="8500",
        direction=Direction.IN,
        category=income,
    )
    add_transaction(session, user, on=date(2026, 12, 5), amount="1980.12", is_transfer=True)
    add_transaction(session, user, on=date(2026, 12, 6), amount="54.90", category=food)
    add_transaction(session, user, on=date(2026, 12, 10), amount="45")
    add_transaction(session, user, on=date(2026, 11, 3), amount="2000", category=housing)
    add_transaction(
        session,
        user,
        on=date(2026, 11, 5),
        amount="8000",
        direction=Direction.IN,
        category=income,
    )
    add_transaction(session, user, on=date(2026, 11, 20), amount="3000", category=food)
    session.flush()


def test_should_total_month_without_transfers(session: Session, user: User) -> None:
    _seed_prototype_month(session, user)

    dashboard = build_dashboard(session, user.id, DECEMBER, TODAY)

    assert dashboard.totals.income == Decimal("8500.00")
    assert dashboard.totals.expense == Decimal("2299.90")
    assert dashboard.result == Decimal("6200.10")


def test_should_compare_running_month_with_same_days_of_previous_month(
    session: Session,
    user: User,
) -> None:
    _seed_prototype_month(session, user)

    comparison = build_dashboard(session, user.id, DECEMBER, TODAY).comparison

    assert comparison.previous.start == date(2026, 11, 1)
    assert comparison.previous.end == date(2026, 11, 10)
    assert comparison.previous_totals.expense == Decimal("2000.00")
    assert comparison.expense_variation == pytest.approx(0.14995)
    assert comparison.income_variation == pytest.approx(0.0625)


def test_should_compare_closed_month_with_whole_previous_month(
    session: Session,
    user: User,
) -> None:
    _seed_prototype_month(session, user)

    comparison = build_dashboard(session, user.id, date(2026, 12, 1), date(2027, 1, 15)).comparison

    assert comparison.previous.end == date(2026, 11, 30)
    assert comparison.previous_totals.expense == Decimal("5000.00")


def test_should_report_no_variation_when_previous_month_is_empty(
    session: Session,
    user: User,
) -> None:
    add_transaction(session, user, on=date(2026, 12, 2), amount="10")
    session.flush()

    comparison = build_dashboard(session, user.id, DECEMBER, TODAY).comparison

    assert comparison.expense_variation is None
    assert comparison.income_variation is None


def test_should_group_spending_by_category_including_uncategorized(
    session: Session,
    user: User,
) -> None:
    _seed_prototype_month(session, user)

    spending = build_dashboard(session, user.id, DECEMBER, TODAY).spending_by_category

    assert [(item.name, item.amount) for item in spending] == [
        ("Moradia", Decimal("2200.00")),
        ("Alimentação", Decimal("54.90")),
        ("Sem categoria", Decimal("45.00")),
    ]
    assert spending[-1].category_id is None


def test_should_accumulate_daily_result_until_today(session: Session, user: User) -> None:
    _seed_prototype_month(session, user)

    daily = build_dashboard(session, user.id, DECEMBER, TODAY).daily

    assert len(daily) == 10
    assert daily[0].cumulative_result == Decimal("-2200.00")
    assert daily[4].cumulative_result == Decimal("6300.00")
    assert daily[-1].cumulative_result == Decimal("6200.10")


def test_should_serve_dashboard_over_http(logged_client: TestClient) -> None:
    response = logged_client.get("/api/dashboard", params={"month": "2026-12"})

    assert response.status_code == 200
    assert response.json()["month"] == "2026-12"
    assert response.json()["totals"] == {"income": "0.00", "expense": "0.00"}


def test_should_reject_invalid_month(logged_client: TestClient) -> None:
    assert logged_client.get("/api/dashboard", params={"month": "2026-13"}).status_code == 422
