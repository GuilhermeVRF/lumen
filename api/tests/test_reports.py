from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Direction, User
from app.services.periods import previous_month
from tests.factories import add_transaction, category_named


def _this_month() -> date:
    return date.today().replace(day=1)


def test_should_total_each_month_and_fill_empty_ones(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    current = _this_month()
    two_months_ago = previous_month(previous_month(current))
    add_transaction(session, user, on=current, amount="100")
    add_transaction(session, user, on=current, amount="900", direction=Direction.IN)
    add_transaction(session, user, on=current, amount="5000", is_transfer=True)
    add_transaction(session, user, on=two_months_ago, amount="40")
    add_transaction(session, user, on=two_months_ago - timedelta(days=1), amount="999")
    session.commit()

    report = logged_client.get("/api/reports/monthly", params={"months": 3}).json()

    assert [row["month"] for row in report] == [
        two_months_ago.strftime("%Y-%m"),
        previous_month(current).strftime("%Y-%m"),
        current.strftime("%Y-%m"),
    ]
    assert [(row["income"], row["expense"]) for row in report] == [
        ("0.00", "40.00"),
        ("0.00", "0.00"),
        ("900.00", "100.00"),
    ]


def test_should_break_expenses_by_category_and_month(
    logged_client: TestClient,
    session: Session,
    user: User,
) -> None:
    current = _this_month()
    last = previous_month(current)
    food = category_named(session, user, "Alimentação")
    add_transaction(session, user, on=current, amount="300", category=food)
    add_transaction(session, user, on=last, amount="200", category=food)
    add_transaction(session, user, on=current, amount="45")
    add_transaction(session, user, on=current, amount="70", direction=Direction.IN, category=food)
    session.commit()

    report = logged_client.get("/api/reports/categories", params={"months": 2}).json()

    assert report["months"] == [last.strftime("%Y-%m"), current.strftime("%Y-%m")]
    assert [(row["name"], row["amounts"]) for row in report["rows"]] == [
        ("Alimentação", ["200.00", "300.00"]),
        ("Sem categoria", ["0.00", "45.00"]),
    ]
