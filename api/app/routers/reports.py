import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.deps import CurrentUser, DbSession
from app.models import Category, Direction, Transaction
from app.services.dashboard import UNCATEGORIZED_COLOR, UNCATEGORIZED_NAME
from app.services.periods import previous_month

router = APIRouter(prefix="/api/reports", tags=["reports"])

ZERO = Decimal("0.00")


class MonthTotals(BaseModel):
    """Money in and out of one month (transfers excluded)."""

    month: str
    income: Decimal
    expense: Decimal


class CategoryRow(BaseModel):
    """Expenses of one category, one amount per month of the report."""

    category_id: int | None
    name: str
    color: str
    amounts: list[Decimal]


class CategoryReport(BaseModel):
    """Expenses by category for consecutive months (oldest first)."""

    months: list[str]
    rows: list[CategoryRow]


@router.get("/monthly", response_model=list[MonthTotals])
def monthly(
    user: CurrentUser,
    session: DbSession,
    months: Annotated[int, Query(ge=1, le=24)] = 12,
) -> list[MonthTotals]:
    """Income and expense of the last ``months`` months, the current one included."""
    month_starts = _last_month_starts(months)
    month_key = func.to_char(Transaction.date, "YYYY-MM")
    rows = session.execute(
        select(
            month_key,
            func.sum(Transaction.amount).filter(Transaction.direction == Direction.IN),
            func.sum(Transaction.amount).filter(Transaction.direction == Direction.OUT),
        )
        .where(
            Transaction.user_id == user.id,
            Transaction.is_transfer.is_(False),
            Transaction.date >= month_starts[0],
        )
        .group_by(month_key)
    ).all()
    by_month = {key: (income or ZERO, expense or ZERO) for key, income, expense in rows}
    totals = []
    for start in month_starts:
        key = start.strftime("%Y-%m")
        income, expense = by_month.get(key, (ZERO, ZERO))
        totals.append(MonthTotals(month=key, income=income, expense=expense))
    return totals


@router.get("/categories", response_model=CategoryReport)
def by_category(
    user: CurrentUser,
    session: DbSession,
    months: Annotated[int, Query(ge=1, le=12)] = 3,
) -> CategoryReport:
    """Expenses per category for the last ``months`` months, biggest total first."""
    month_starts = _last_month_starts(months)
    keys = [start.strftime("%Y-%m") for start in month_starts]
    month_key = func.to_char(Transaction.date, "YYYY-MM")
    rows = session.execute(
        select(
            Transaction.category_id,
            Category.name,
            Category.color,
            month_key,
            func.sum(Transaction.amount),
        )
        .outerjoin(Category, Category.id == Transaction.category_id)
        .where(
            Transaction.user_id == user.id,
            Transaction.is_transfer.is_(False),
            Transaction.direction == Direction.OUT,
            Transaction.date >= month_starts[0],
        )
        .group_by(Transaction.category_id, Category.name, Category.color, month_key)
    ).all()

    table: dict[int | None, CategoryRow] = {}
    for category_id, name, color, key, total in rows:
        row = table.setdefault(
            category_id,
            CategoryRow(
                category_id=category_id,
                name=name or UNCATEGORIZED_NAME,
                color=color or UNCATEGORIZED_COLOR,
                amounts=[ZERO] * len(keys),
            ),
        )
        row.amounts[keys.index(key)] = total
    ordered = sorted(table.values(), key=lambda row: sum(row.amounts), reverse=True)
    return CategoryReport(months=keys, rows=ordered)


def _last_month_starts(count: int) -> list[datetime.date]:
    """First days of the last ``count`` months, oldest first, ending in the current one."""
    starts = [datetime.date.today().replace(day=1)]
    while len(starts) < count:
        starts.append(previous_month(starts[-1]))
    return list(reversed(starts))
