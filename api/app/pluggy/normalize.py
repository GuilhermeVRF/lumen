"""Turn Pluggy payloads into the shape of Lumen's ``Account`` and ``Transaction`` rows."""

import datetime
from dataclasses import dataclass
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.models import AccountType, Direction, TransactionStatus
from app.pluggy.schemas import PluggyAccountData, PluggyTransactionData

CENTS = Decimal("0.01")

# On a credit card, the bill payment arrives as a credit; the same money already left
# the checking account, so counting both would double the expense.
_OUT_OF_TOTALS_OPERATIONS = frozenset({"PAGAMENTO_FATURA"})


@dataclass(frozen=True)
class NormalizedTransaction:
    """Bank-owned fields of an imported transaction (user annotations are not here)."""

    pluggy_transaction_id: str
    date: datetime.date
    description: str
    amount: Decimal
    direction: Direction
    status: TransactionStatus
    pluggy_category_id: str | None
    pluggy_category: str | None
    merchant_name: str | None
    operation_type: str | None
    suggested_transfer: bool


@dataclass(frozen=True)
class NormalizedAccount:
    """Fields of an account as Lumen stores them."""

    pluggy_account_id: str
    type: AccountType
    subtype: str | None
    name: str
    marketing_name: str | None
    number: str | None
    currency: str
    balance: Decimal
    credit_limit: Decimal | None
    available_credit_limit: Decimal | None
    balance_close_date: datetime.date | None
    balance_due_date: datetime.date | None


def normalize_transaction(
    data: PluggyTransactionData,
    timezone: str,
) -> NormalizedTransaction | None:
    """Map a Pluggy transaction, or return ``None`` for rows Lumen cannot store (zero amount).

    Direction comes from ``type`` (DEBIT = money out, CREDIT = money in) rather than the
    sign of ``amount``, because Pluggy uses opposite sign conventions for checking
    accounts and credit cards.
    """
    amount = abs(data.amount).quantize(CENTS)
    if amount == 0:
        return None
    return NormalizedTransaction(
        pluggy_transaction_id=data.id,
        date=local_date(data.date, timezone),
        description=data.description.strip()[:255] or "Sem descrição",
        amount=amount,
        direction=Direction.OUT if data.type == "DEBIT" else Direction.IN,
        status=TransactionStatus.PENDING if data.status == "PENDING" else TransactionStatus.POSTED,
        pluggy_category_id=data.category_id,
        pluggy_category=data.category,
        merchant_name=data.merchant.name if data.merchant else None,
        operation_type=data.operation_type,
        suggested_transfer=data.operation_type in _OUT_OF_TOTALS_OPERATIONS,
    )


def local_date(moment: datetime.datetime, timezone: str) -> datetime.date:
    """The calendar date of a Pluggy timestamp as seen in ``timezone``.

    Many institutions report only a date, which Pluggy sends as midnight UTC; shifting
    that to GMT-3 would move it to the previous day, so midnight UTC is read as a plain
    date and only real timestamps are converted.
    """
    utc_moment = moment.astimezone(datetime.UTC)
    if utc_moment.time() == datetime.time(0, 0):
        return utc_moment.date()
    return utc_moment.astimezone(ZoneInfo(timezone)).date()


def normalize_account(data: PluggyAccountData) -> NormalizedAccount | None:
    """Map a Pluggy account, or return ``None`` for account types Lumen doesn't track."""
    try:
        account_type = AccountType(data.type)
    except ValueError:
        return None
    credit = data.credit_data
    return NormalizedAccount(
        pluggy_account_id=data.id,
        type=account_type,
        subtype=data.subtype,
        name=(data.marketing_name or data.name)[:160],
        marketing_name=data.marketing_name,
        number=data.number,
        currency=data.currency_code,
        balance=data.balance.quantize(CENTS),
        credit_limit=_cents(credit.credit_limit) if credit else None,
        available_credit_limit=_cents(credit.available_credit_limit) if credit else None,
        balance_close_date=credit.balance_close_date if credit else None,
        balance_due_date=credit.balance_due_date if credit else None,
    )


def _cents(value: Decimal | None) -> Decimal | None:
    return value.quantize(CENTS) if value is not None else None
