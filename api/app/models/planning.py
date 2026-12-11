import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models._common import TimestampMixin, str_enum
from app.models.category import Category
from app.models.transaction import Direction, Transaction


class Frequency(StrEnum):
    """How often a planned entry repeats."""

    ONCE = "once"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"


class PlannedEntry(TimestampMixin, Base):
    """A bill or income the user expects (rent on the 1st, salary on the 5th…).

    Occurrences are computed from the rule when needed, never stored, so editing the
    rule changes every future occurrence at once.
    """

    __tablename__ = "planned_entries"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("interval >= 1", name="interval_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    direction: Mapped[Direction] = mapped_column(str_enum(Direction))
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"),
    )
    start_date: Mapped[datetime.date] = mapped_column(Date)
    frequency: Mapped[Frequency] = mapped_column(str_enum(Frequency))
    interval: Mapped[int] = mapped_column(default=1)
    # At most one of these ends the series; neither means "forever".
    count: Mapped[int | None] = mapped_column()
    until: Mapped[datetime.date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    notes: Mapped[str | None] = mapped_column(Text)

    category: Mapped[Category | None] = relationship(lazy="joined")


class PlannedPayment(Base):
    """Marks one occurrence of a planned entry as paid, by a transaction or by hand."""

    __tablename__ = "planned_payments"
    __table_args__ = (UniqueConstraint("planned_entry_id", "occurrence_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    planned_entry_id: Mapped[int] = mapped_column(
        ForeignKey("planned_entries.id", ondelete="CASCADE"),
    )
    occurrence_date: Mapped[datetime.date] = mapped_column(Date)
    # None when the user marked it paid without a matching transaction.
    transaction_id: Mapped[int | None] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"),
        unique=True,
    )

    transaction: Mapped[Transaction | None] = relationship(lazy="joined")


class CategoryBudget(TimestampMixin, Base):
    """Monthly spending limit for one category."""

    __tablename__ = "category_budgets"
    __table_args__ = (
        UniqueConstraint("user_id", "category_id"),
        CheckConstraint("monthly_limit > 0", name="limit_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    monthly_limit: Mapped[Decimal] = mapped_column(Numeric(14, 2))

    category: Mapped[Category] = relationship(lazy="joined")
