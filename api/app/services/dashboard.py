from datetime import date
from decimal import Decimal

from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.orm import Session

from app.models import Account, AccountType, Category, Direction, PluggyItem, Transaction
from app.schemas.dashboard import (
    Balances,
    CategorySpending,
    Comparison,
    DailyPoint,
    Dashboard,
    PeriodOut,
    PlannedItem,
    Totals,
)
from app.services.periods import Period, clamp_to_day, month_period, previous_month
from app.services.planning import PlannedOccurrence, occurrences_in

ZERO = Decimal("0.00")
UNCATEGORIZED_NAME = "Sem categoria"
UNCATEGORIZED_COLOR = "#A8A29E"


def build_dashboard(session: Session, user_id: int, month_start: date, today: date) -> Dashboard:
    """Assemble the overview of ``month_start``'s month as seen on ``today``.

    For the running month, the comparison uses the same days of the previous month
    (1st to today) so a partial month isn't compared against a full one.
    """
    period = month_period(month_start)
    totals = _totals(session, user_id, period)
    planned = occurrences_in(session, user_id, period, today)
    result = totals.income - totals.expense
    return Dashboard(
        month=month_start.strftime("%Y-%m"),
        period=PeriodOut(start=period.start, end=period.end),
        balances=_balances(session, user_id),
        totals=totals,
        result=result,
        comparison=_comparison(session, user_id, period, today),
        spending_by_category=_spending_by_category(session, user_id, period),
        daily=_daily(session, user_id, _elapsed(period, today)),
        planned=[
            PlannedItem(
                entry_id=item.entry.id,
                name=item.entry.name,
                date=item.occurrence.date,
                amount=item.entry.amount,
                direction=item.entry.direction,
                status=item.status.value,
            )
            for item in planned
        ],
        forecast_result=_forecast(result, planned, period, today),
    )


def _balances(session: Session, user_id: int) -> Balances:
    rows = session.execute(
        select(Account.type, func.coalesce(func.sum(Account.balance), ZERO), func.count())
        .join(PluggyItem, PluggyItem.id == Account.item_id)
        .where(Account.user_id == user_id, PluggyItem.status != "DELETED")
        .group_by(Account.type)
    ).all()
    by_type = {account_type: (total, count) for account_type, total, count in rows}
    bank_total, bank_count = by_type.get(AccountType.BANK, (ZERO, 0))
    card_total, card_count = by_type.get(AccountType.CREDIT, (ZERO, 0))
    return Balances(
        accounts=bank_total,
        credit_cards_open=card_total,
        accounts_count=bank_count + card_count,
    )


def _forecast(
    result: Decimal,
    planned: list[PlannedOccurrence],
    period: Period,
    today: date,
) -> Decimal:
    """Month result after the planned entries that are not settled yet.

    Closed months have nothing left to happen, so their forecast is the result itself.
    """
    if period.end < today:
        return result
    pending = (item for item in planned if not item.is_settled)
    return result + sum(
        (
            item.entry.amount if item.entry.direction == Direction.IN else -item.entry.amount
            for item in pending
        ),
        ZERO,
    )


def _totals(session: Session, user_id: int, period: Period) -> Totals:
    income_sum = func.coalesce(
        func.sum(case((Transaction.direction == Direction.IN, Transaction.amount))), ZERO
    )
    expense_sum = func.coalesce(
        func.sum(case((Transaction.direction == Direction.OUT, Transaction.amount))), ZERO
    )
    income, expense = session.execute(
        select(income_sum, expense_sum).where(*_counted(user_id, period))
    ).one()
    return Totals(income=income, expense=expense)


def _comparison(session: Session, user_id: int, period: Period, today: date) -> Comparison:
    current = _elapsed(period, today)
    previous_full = month_period(previous_month(period.start))
    previous = (
        previous_full if current.end == period.end else clamp_to_day(previous_full, current.end.day)
    )
    current_totals = _totals(session, user_id, current)
    previous_totals = _totals(session, user_id, previous)
    return Comparison(
        current=PeriodOut(start=current.start, end=current.end),
        previous=PeriodOut(start=previous.start, end=previous.end),
        previous_totals=previous_totals,
        income_variation=_variation(current_totals.income, previous_totals.income),
        expense_variation=_variation(current_totals.expense, previous_totals.expense),
    )


def _elapsed(period: Period, today: date) -> Period:
    """The part of ``period`` up to ``today`` (the whole period if it already ended)."""
    if period.start <= today <= period.end:
        return Period(period.start, today)
    return period


def _variation(current: Decimal, previous: Decimal) -> float | None:
    if previous == 0:
        return None
    return float((current - previous) / previous)


def _spending_by_category(
    session: Session,
    user_id: int,
    period: Period,
) -> list[CategorySpending]:
    amount = func.sum(Transaction.amount).label("amount")
    rows = session.execute(
        select(Transaction.category_id, Category.name, Category.color, amount)
        .outerjoin(Category, Category.id == Transaction.category_id)
        .where(*_counted(user_id, period), Transaction.direction == Direction.OUT)
        .group_by(Transaction.category_id, Category.name, Category.color)
        .order_by(amount.desc())
    ).all()
    return [
        CategorySpending(
            category_id=category_id,
            name=name or UNCATEGORIZED_NAME,
            color=color or UNCATEGORIZED_COLOR,
            amount=total,
        )
        for category_id, name, color, total in rows
    ]


def _daily(session: Session, user_id: int, period: Period) -> list[DailyPoint]:
    rows = session.execute(
        select(
            Transaction.date,
            func.coalesce(
                func.sum(case((Transaction.direction == Direction.IN, Transaction.amount))), ZERO
            ),
            func.coalesce(
                func.sum(case((Transaction.direction == Direction.OUT, Transaction.amount))), ZERO
            ),
        )
        .where(*_counted(user_id, period))
        .group_by(Transaction.date)
    ).all()
    by_day = {day: (income, expense) for day, income, expense in rows}

    points: list[DailyPoint] = []
    running = ZERO
    for day in period.days():
        income, expense = by_day.get(day, (ZERO, ZERO))
        running += income - expense
        points.append(
            DailyPoint(date=day, income=income, expense=expense, cumulative_result=running)
        )
    return points


def _counted(user_id: int, period: Period) -> tuple[ColumnElement[bool], ...]:
    """Filters shared by every aggregate: the user's non-transfer rows inside ``period``."""
    return (
        Transaction.user_id == user_id,
        Transaction.is_transfer.is_(False),
        Transaction.date.between(period.start, period.end),
    )
