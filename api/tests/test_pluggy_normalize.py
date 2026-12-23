import datetime
from decimal import Decimal
from typing import Any

import pytest

from app.models import AccountType, Direction, TransactionStatus
from app.pluggy.normalize import (
    NormalizedTransaction,
    local_date,
    normalize_account,
    normalize_transaction,
)
from app.pluggy.schemas import PluggyAccountData, PluggyTransactionData
from tests.fake_pluggy import bank_account, card_account, transaction

TZ = "America/Sao_Paulo"


def _payload(**kwargs: Any) -> PluggyTransactionData:
    return PluggyTransactionData.model_validate(transaction("tx", "acc", **kwargs))


def _normalize(**kwargs: Any) -> NormalizedTransaction:
    normalized = normalize_transaction(_payload(**kwargs), TZ)
    assert normalized is not None
    return normalized


@pytest.mark.parametrize(
    ("amount", "kind", "direction"),
    [
        (-2200, "DEBIT", Direction.OUT),
        (8500, "CREDIT", Direction.IN),
        (54.9, "DEBIT", Direction.OUT),
        (-1980.12, "CREDIT", Direction.IN),
    ],
    ids=["bank debit", "bank credit", "card purchase", "card bill payment"],
)
def test_should_take_direction_from_type_and_keep_amount_positive(
    amount: float,
    kind: str,
    direction: Direction,
) -> None:
    normalized = _normalize(amount=amount, kind=kind)

    assert normalized.direction == direction
    assert normalized.amount == abs(Decimal(str(amount))).quantize(Decimal("0.01"))


def test_should_keep_card_bill_payment_out_of_totals() -> None:
    normalized = _normalize(amount=-1980.12, kind="CREDIT", operation_type="PAGAMENTO_FATURA")

    assert normalized.suggested_transfer is True


def test_should_map_pending_status() -> None:
    normalized = _normalize(amount=-1, kind="DEBIT", status="PENDING")

    assert normalized.status == TransactionStatus.PENDING


def test_should_skip_zero_amount() -> None:
    assert normalize_transaction(_payload(amount=0, kind="DEBIT"), TZ) is None


@pytest.mark.parametrize(
    ("timestamp", "expected"),
    [
        ("2026-12-05T00:00:00+00:00", datetime.date(2026, 12, 5)),
        ("2026-12-06T02:30:00+00:00", datetime.date(2026, 12, 5)),
        ("2026-12-06T15:00:00+00:00", datetime.date(2026, 12, 6)),
    ],
    ids=["date-only midnight UTC", "early UTC is previous day in Brazil", "afternoon"],
)
def test_should_resolve_local_date(timestamp: str, expected: datetime.date) -> None:
    assert local_date(datetime.datetime.fromisoformat(timestamp), TZ) == expected


def test_should_normalize_credit_card_account() -> None:
    account = normalize_account(PluggyAccountData.model_validate(card_account()))

    assert account is not None
    assert account.type == AccountType.CREDIT
    assert account.name == "Ultravioleta"
    assert account.credit_limit == Decimal("8000.00")
    assert account.balance_due_date == datetime.date(2026, 12, 12)


def test_should_skip_unknown_account_types() -> None:
    payload = bank_account() | {"type": "INVESTMENT"}

    assert normalize_account(PluggyAccountData.model_validate(payload)) is None
