import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models._common import TimestampMixin, str_enum


class AccountType(StrEnum):
    """Pluggy account families: checking/savings or credit card/loan."""

    BANK = "BANK"
    CREDIT = "CREDIT"


class PluggyItem(TimestampMixin, Base):
    """A connection to one institution through Pluggy (a Pluggy "item")."""

    __tablename__ = "pluggy_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    pluggy_item_id: Mapped[str] = mapped_column(String(64), unique=True)
    connector_id: Mapped[int | None] = mapped_column(Integer)
    connector_name: Mapped[str] = mapped_column(String(120))
    connector_image_url: Mapped[str | None] = mapped_column(String(500))
    connector_color: Mapped[str | None] = mapped_column(String(16))
    # Raw Pluggy values (UPDATED, LOGIN_ERROR…); kept as text because Pluggy adds new ones.
    status: Mapped[str] = mapped_column(String(40))
    execution_status: Mapped[str | None] = mapped_column(String(60))
    error_code: Mapped[str | None] = mapped_column(String(80))
    error_message: Mapped[str | None] = mapped_column(Text)
    consent_expires_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))
    pluggy_updated_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))
    last_synced_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))

    accounts: Mapped[list["Account"]] = relationship(
        back_populates="item",
        cascade="all, delete-orphan",
        order_by="Account.type, Account.name",
    )


class Account(TimestampMixin, Base):
    """A checking/savings account or credit card inside a Pluggy item."""

    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("pluggy_items.id", ondelete="CASCADE"),
        index=True,
    )
    pluggy_account_id: Mapped[str] = mapped_column(String(64), unique=True)
    type: Mapped[AccountType] = mapped_column(str_enum(AccountType))
    subtype: Mapped[str | None] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(160))
    marketing_name: Mapped[str | None] = mapped_column(String(160))
    number: Mapped[str | None] = mapped_column(String(60))
    currency: Mapped[str] = mapped_column(String(3))
    # BANK: available balance. CREDIT: open bill amount (what is owed on the card).
    balance: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    credit_limit: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    available_credit_limit: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    balance_close_date: Mapped[datetime.date | None] = mapped_column(Date)
    balance_due_date: Mapped[datetime.date | None] = mapped_column(Date)

    item: Mapped[PluggyItem] = relationship(back_populates="accounts")


class WebhookEventStatus(StrEnum):
    """Processing state of a stored webhook notification."""

    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"


class WebhookEvent(Base):
    """A Pluggy notification, stored before processing so nothing is lost on a crash."""

    __tablename__ = "webhook_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), unique=True)
    event: Mapped[str] = mapped_column(String(80))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[WebhookEventStatus] = mapped_column(
        str_enum(WebhookEventStatus),
        default=WebhookEventStatus.PENDING,
        server_default=WebhookEventStatus.PENDING.value,
        index=True,
    )
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Text)
    next_attempt_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    received_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    processed_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))
