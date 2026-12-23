"""Detect money moved between the user's own accounts so it stays out of the totals."""

import datetime
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CategorySource, Direction, Transaction, TransactionSource
from app.services.categorization import Categorizer

MAX_DAYS_APART = 2


def match_internal_transfers(session: Session, user_id: int, since: datetime.date) -> int:
    """Pair an outflow in one account with an inflow of the same amount in another.

    Example: a PIX from Itaú to Nubank, or the checking-account side of a card bill.
    A pair is marked only when each side has exactly one candidate within
    ``MAX_DAYS_APART`` days, so recurring equal amounts (two R$ 50 transfers to
    different people) are not paired by guesswork. Rows the user edited are left alone.

    Returns:
        The number of pairs marked.
    """
    candidates = list(
        session.scalars(
            select(Transaction).where(
                Transaction.user_id == user_id,
                Transaction.source == TransactionSource.PLUGGY,
                Transaction.account_id.is_not(None),
                Transaction.date >= since,
                Transaction.transfer_locked.is_(False),
                Transaction.category_source.is_distinct_from(CategorySource.USER),
                Transaction.category_source.is_distinct_from(CategorySource.TRANSFER),
            )
        )
    )
    outflows: defaultdict[Decimal, list[Transaction]] = defaultdict(list)
    inflows: defaultdict[Decimal, list[Transaction]] = defaultdict(list)
    for transaction in candidates:
        side = outflows if transaction.direction == Direction.OUT else inflows
        side[transaction.amount].append(transaction)

    transfer_category_id = Categorizer(session, user_id).transfer_category_id
    paired: set[int] = set()
    pairs = 0
    for amount, outs in outflows.items():
        for outflow in outs:
            inflow = _single_counterpart(outflow, inflows[amount], paired)
            if inflow is None or _single_counterpart(inflow, outs, paired) is not outflow:
                continue
            for transaction in (outflow, inflow):
                transaction.is_transfer = True
                transaction.category_source = CategorySource.TRANSFER
                transaction.category_id = transfer_category_id
                paired.add(transaction.id)
            pairs += 1
    session.commit()
    return pairs


def _single_counterpart(
    transaction: Transaction,
    others: list[Transaction],
    paired: set[int],
) -> Transaction | None:
    matches = [
        other
        for other in others
        if other.id not in paired
        and other.account_id != transaction.account_id
        and abs((other.date - transaction.date).days) <= MAX_DAYS_APART
    ]
    return matches[0] if len(matches) == 1 else None
