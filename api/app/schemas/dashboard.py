import datetime
from decimal import Decimal

from pydantic import BaseModel

from app.models import Direction


class PeriodOut(BaseModel):
    """An inclusive date range."""

    start: datetime.date
    end: datetime.date


class Totals(BaseModel):
    """Money in and out over a period, transfers excluded."""

    income: Decimal
    expense: Decimal


class Balances(BaseModel):
    """Current balances from the connected accounts (zero when nothing is connected)."""

    accounts: Decimal
    credit_cards_open: Decimal
    accounts_count: int


class Comparison(BaseModel):
    """The current window against the same window of the previous month.

    Variations are ratios (0.076 = +7.6%) and ``None`` when the previous value is zero.
    """

    current: PeriodOut
    previous: PeriodOut
    previous_totals: Totals
    income_variation: float | None
    expense_variation: float | None


class CategorySpending(BaseModel):
    """Expenses of one category in the month (``category_id`` is ``None`` for uncategorized)."""

    category_id: int | None
    name: str
    color: str
    amount: Decimal


class DailyPoint(BaseModel):
    """Movements of one day plus the month's running result up to it."""

    date: datetime.date
    income: Decimal
    expense: Decimal
    cumulative_result: Decimal


class PlannedItem(BaseModel):
    """A planned bill/income of the month as the overview lists it."""

    entry_id: int
    name: str
    date: datetime.date
    amount: Decimal
    direction: Direction
    status: str


class Dashboard(BaseModel):
    """Everything the overview screen needs for one month."""

    month: str
    period: PeriodOut
    balances: Balances
    totals: Totals
    result: Decimal
    comparison: Comparison
    spending_by_category: list[CategorySpending]
    daily: list[DailyPoint]
    planned: list[PlannedItem]
    # Result plus planned income still to arrive minus planned bills still to pay.
    forecast_result: Decimal
