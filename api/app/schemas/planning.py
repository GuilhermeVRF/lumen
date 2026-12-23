import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models import Direction, Frequency
from app.schemas.category import CategoryOut

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Amount = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class PlannedEntryCreate(BaseModel):
    """A bill or income to expect. ``count`` and ``until`` are alternative endings."""

    name: Name
    amount: Amount
    direction: Direction = Direction.OUT
    category_id: int | None = None
    start_date: datetime.date
    frequency: Frequency = Frequency.MONTHLY
    interval: Annotated[int, Field(ge=1, le=60)] = 1
    count: Annotated[int, Field(ge=1, le=600)] | None = None
    until: datetime.date | None = None
    notes: Notes | None = None

    @model_validator(mode="after")
    def _one_ending(self) -> Self:
        if self.count is not None and self.until is not None:
            raise ValueError("use count or until, not both")
        if self.until is not None and self.until < self.start_date:
            raise ValueError("until must not be before start_date")
        return self


class PlannedEntryUpdate(BaseModel):
    """Partial update; send ``count``/``until`` as null to make the series endless."""

    name: Name | None = None
    amount: Amount | None = None
    direction: Direction | None = None
    category_id: int | None = None
    start_date: datetime.date | None = None
    frequency: Frequency | None = None
    interval: Annotated[int, Field(ge=1, le=60)] | None = None
    count: Annotated[int, Field(ge=1, le=600)] | None = None
    until: datetime.date | None = None
    is_active: bool | None = None
    notes: Notes | None = None


class PlannedEntryOut(BaseModel):
    """A planned entry with its next due date."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    amount: Decimal
    direction: Direction
    category: CategoryOut | None
    start_date: datetime.date
    frequency: Frequency
    interval: int
    count: int | None
    until: datetime.date | None
    is_active: bool
    notes: str | None
    next_occurrence: datetime.date | None = None


class TransactionBrief(BaseModel):
    """Just enough of a transaction to recognize it in a reconciliation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    date: datetime.date
    description: str
    amount: Decimal
    direction: Direction
    account_name: str | None = None


class PaymentOut(BaseModel):
    """How an occurrence was paid (``transaction`` is None when marked by hand)."""

    transaction: TransactionBrief | None


class OccurrenceOut(BaseModel):
    """One due date of a planned entry and its reconciliation state."""

    entry_id: int
    name: str
    amount: Decimal
    direction: Direction
    category: CategoryOut | None
    frequency: Frequency
    date: datetime.date
    index: int
    total: int | None
    status: str
    payment: PaymentOut | None
    suggestions: list[TransactionBrief]


class PlanningTotals(BaseModel):
    """Planned money of the month, split by what is already settled."""

    planned_expense: Decimal
    settled_expense: Decimal
    open_expense: Decimal
    planned_income: Decimal
    settled_income: Decimal


class PlanningMonth(BaseModel):
    """Everything the planning screen shows for one month."""

    month: str
    totals: PlanningTotals
    occurrences: list[OccurrenceOut]


class PaymentRequest(BaseModel):
    """Mark an occurrence paid by ``transaction_id``, or by hand when it is null."""

    transaction_id: int | None = None


class BudgetOut(BaseModel):
    """A category's monthly limit, what was spent and what is still planned this month."""

    category: CategoryOut
    monthly_limit: Decimal
    spent: Decimal
    planned_remaining: Decimal


class BudgetUpdate(BaseModel):
    """Set a category's monthly limit."""

    monthly_limit: Amount
