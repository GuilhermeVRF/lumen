import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Numeric, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models._common import TimestampMixin, str_enum
from app.models.category import Category
from app.models.pluggy import Account


class Direction(StrEnum):
    """Whether money entered or left the user's accounts."""

    IN = "in"
    OUT = "out"


class TransactionSource(StrEnum):
    """Where a transaction came from."""

    MANUAL = "manual"
    PLUGGY = "pluggy"


class TransactionStatus(StrEnum):
    """Settlement state reported by the bank (manual entries are posted)."""

    PENDING = "pending"
    POSTED = "posted"


class CategorySource(StrEnum):
    """Who chose a transaction's category; only ``USER`` and ``TRANSFER`` are never redone."""

    USER = "user"
    RULE = "rule"
    MAPPING = "mapping"
    TRANSFER = "transfer"


class Transaction(TimestampMixin, Base):
    """A single money movement. ``amount`` is always positive; ``direction`` gives the sign."""

    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        Index("ix_transactions_user_date", "user_id", "date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    source: Mapped[TransactionSource] = mapped_column(str_enum(TransactionSource))
    status: Mapped[TransactionStatus] = mapped_column(str_enum(TransactionStatus))
    date: Mapped[datetime.date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(String(255))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    direction: Mapped[Direction] = mapped_column(str_enum(Direction))
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"),
        index=True,
    )
    is_transfer: Mapped[bool] = mapped_column(default=False, server_default=false())
    notes: Mapped[str | None] = mapped_column(Text)
    category_source: Mapped[CategorySource | None] = mapped_column(str_enum(CategorySource))
    # Set when the user toggles "fora dos totais" by hand: automation stops touching it.
    transfer_locked: Mapped[bool] = mapped_column(default=False, server_default=false())

    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        index=True,
    )
    pluggy_transaction_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    pluggy_category_id: Mapped[str | None] = mapped_column(String(16))
    pluggy_category: Mapped[str | None] = mapped_column(String(120))
    merchant_name: Mapped[str | None] = mapped_column(String(160))
    operation_type: Mapped[str | None] = mapped_column(String(60))

    category: Mapped[Category | None] = relationship(lazy="joined")
    account: Mapped[Account | None] = relationship(lazy="joined")
