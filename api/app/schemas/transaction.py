import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models import (
    AccountType,
    CategorySource,
    Direction,
    TransactionSource,
    TransactionStatus,
)
from app.schemas.category import CategoryOut

Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Amount = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class TransferFilter(StrEnum):
    """How the list treats transactions kept out of totals."""

    INCLUDE = "include"
    EXCLUDE = "exclude"
    ONLY = "only"


class AccountSummary(BaseModel):
    """The account a transaction belongs to (``None`` for manual entries)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: AccountType


class TransactionOut(BaseModel):
    """A transaction as returned by the API (``amount`` is always positive)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    date: datetime.date
    description: str
    amount: Decimal
    direction: Direction
    status: TransactionStatus
    source: TransactionSource
    category: CategoryOut | None
    category_source: CategorySource | None
    account: AccountSummary | None
    merchant_name: str | None
    is_transfer: bool
    transfer_locked: bool
    notes: str | None


class TransactionPage(BaseModel):
    """One page of transactions plus the cursor for the next one (``None`` at the end)."""

    items: list[TransactionOut]
    next_cursor: str | None


class TransactionSummary(BaseModel):
    """Totals of a filtered list (``income``/``expense`` exclude transfers)."""

    count: int
    income: Decimal
    expense: Decimal
    outside_totals: int


class TransactionCreate(BaseModel):
    """A manual entry."""

    date: datetime.date
    description: Description
    amount: Amount
    direction: Direction
    category_id: int | None = None
    is_transfer: bool = False
    notes: Notes | None = None


class TransactionUpdate(BaseModel):
    """Partial update. Imported (Pluggy) transactions only accept the annotation fields."""

    date: datetime.date | None = None
    description: Description | None = None
    amount: Amount | None = None
    direction: Direction | None = None
    category_id: int | None = None
    is_transfer: bool | None = None
    notes: Notes | None = None


ANNOTATION_FIELDS = frozenset({"category_id", "is_transfer", "notes"})
