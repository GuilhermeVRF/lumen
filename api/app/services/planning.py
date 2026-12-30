"""Planned bills and income per month, their reconciliation with real transactions, budgets."""

import datetime
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    CategoryBudget,
    Direction,
    PlannedEntry,
    PlannedPayment,
    Transaction,
)
from app.services.periods import Period, month_period, previous_month
from app.services.recurrence import Occurrence, Schedule, occurrences_between

# A transaction suggested as the payment of an occurrence must be this close to it.
AMOUNT_TOLERANCE = Decimal("0.05")
DAYS_TOLERANCE = 5
MAX_SUGGESTIONS = 3
ZERO = Decimal("0.00")


class OccurrenceStatus(StrEnum):
    """Where an occurrence stands, from the user's point of view."""

    PAID = "paid"
    SUGGESTED = "suggested"
    LATE = "late"
    OPEN = "open"


@dataclass
class PlannedOccurrence:
    """One due date of a planned entry, with its payment or the likely candidates."""

    entry: PlannedEntry
    occurrence: Occurrence
    status: OccurrenceStatus
    payment: PlannedPayment | None = None
    suggestions: list[Transaction] = field(default_factory=list)

    @property
    def is_settled(self) -> bool:
        """Paid, or very likely paid already (a matching transaction exists)."""
        return self.status in {OccurrenceStatus.PAID, OccurrenceStatus.SUGGESTED}


def schedule_of(entry: PlannedEntry) -> Schedule:
    """The recurrence rule of an entry."""
    return Schedule(
        start=entry.start_date,
        frequency=entry.frequency,
        interval=entry.interval,
        count=entry.count,
        until=entry.until,
    )


def occurrences_in(
    session: Session,
    user_id: int,
    period: Period,
    today: datetime.date,
) -> list[PlannedOccurrence]:
    """Every occurrence of the user's active entries inside ``period``, ordered by date."""
    entries = list(
        session.scalars(
            select(PlannedEntry).where(
                PlannedEntry.user_id == user_id,
                PlannedEntry.is_active.is_(True),
            )
        )
    )
    payments = {
        (payment.planned_entry_id, payment.occurrence_date): payment
        for payment in session.scalars(
            select(PlannedPayment).where(
                PlannedPayment.user_id == user_id,
                PlannedPayment.occurrence_date.between(period.start, period.end),
            )
        )
    }
    candidates = _candidate_transactions(session, user_id, period)

    result: list[PlannedOccurrence] = []
    claimed: set[int] = set()
    for entry in entries:
        for occurrence in occurrences_between(schedule_of(entry), period.start, period.end):
            result.append(
                _classify(entry, occurrence, payments, candidates, claimed, today),
            )
    return sorted(result, key=lambda item: (item.occurrence.date, item.entry.name))


def budgets_for(
    session: Session,
    user_id: int,
    month_start: datetime.date,
    today: datetime.date,
) -> list[tuple[CategoryBudget, Decimal, Decimal]]:
    """(budget, spent, still planned) for each category with a monthly limit."""
    period = month_period(month_start)
    budgets = list(session.scalars(select(CategoryBudget).where(CategoryBudget.user_id == user_id)))
    spent_by_category = dict(
        session.execute(
            select(Transaction.category_id, func.sum(Transaction.amount))
            .where(
                Transaction.user_id == user_id,
                Transaction.direction == Direction.OUT,
                Transaction.is_transfer.is_(False),
                Transaction.date.between(period.start, period.end),
            )
            .group_by(Transaction.category_id)
        ).all()
    )
    planned_by_category: dict[int | None, Decimal] = {}
    for item in occurrences_in(session, user_id, period, today):
        if item.entry.direction == Direction.OUT and not item.is_settled:
            key = item.entry.category_id
            planned_by_category[key] = planned_by_category.get(key, ZERO) + item.entry.amount
    return sorted(
        (
            (
                budget,
                spent_by_category.get(budget.category_id) or ZERO,
                planned_by_category.get(budget.category_id, ZERO),
            )
            for budget in budgets
        ),
        key=lambda row: row[0].category.name,
    )


def auto_reconcile(session: Session, user_id: int, today: datetime.date) -> list[PlannedPayment]:
    """Mark occurrences paid by their transaction when the match is unambiguous.

    Looks at open occurrences from the start of last month up to a few days ahead (a bill
    is often paid early) and at transactions that already happened. An occurrence and a
    transaction are linked only when each is the other's single closest match, so a tie or
    a transaction that fits two occurrences better than one is left for the user. Adds the
    payments to the session without committing.
    """
    period = Period(
        previous_month(today.replace(day=1)),
        today + datetime.timedelta(days=DAYS_TOLERANCE),
    )
    open_items = [
        item for item in occurrences_in(session, user_id, period, today) if item.payment is None
    ]
    candidates = [
        transaction
        for transaction in _candidate_transactions(session, user_id, period)
        if transaction.date <= today
    ]

    best_transaction: dict[int, Transaction] = {}
    contenders: dict[int, list[tuple[tuple[Decimal, int], int]]] = {}
    for index, item in enumerate(open_items):
        due = item.occurrence.date
        ranked = [
            (_distance(item.entry, due, transaction), transaction)
            for transaction in _matches(item.entry, due, candidates)
        ]
        closest = _single_closest(ranked)
        if closest is not None:
            best_transaction[index] = closest
        for distance, transaction in ranked:
            contenders.setdefault(transaction.id, []).append((distance, index))

    payments: list[PlannedPayment] = []
    for index, transaction in best_transaction.items():
        if _single_closest(contenders[transaction.id]) != index:
            continue
        item = open_items[index]
        payment = PlannedPayment(
            user_id=user_id,
            planned_entry_id=item.entry.id,
            occurrence_date=item.occurrence.date,
            transaction_id=transaction.id,
        )
        session.add(payment)
        payments.append(payment)
    session.flush()
    return payments


def _single_closest[T](ranked: list[tuple[tuple[Decimal, int], T]]) -> T | None:
    """The item with the smallest distance, or None when there is none or it is a tie."""
    ordered = sorted(ranked, key=lambda pair: pair[0])
    if not ordered or (len(ordered) > 1 and ordered[0][0] == ordered[1][0]):
        return None
    return ordered[0][1]


def _candidate_transactions(session: Session, user_id: int, period: Period) -> list[Transaction]:
    """Unlinked, counted transactions near the period that could pay an occurrence."""
    margin = datetime.timedelta(days=DAYS_TOLERANCE)
    linked = select(PlannedPayment.transaction_id).where(PlannedPayment.transaction_id.is_not(None))
    return list(
        session.scalars(
            select(Transaction).where(
                Transaction.user_id == user_id,
                Transaction.is_transfer.is_(False),
                Transaction.date.between(period.start - margin, period.end + margin),
                Transaction.id.not_in(linked),
            )
        )
    )


def _classify(
    entry: PlannedEntry,
    occurrence: Occurrence,
    payments: dict[tuple[int, datetime.date], PlannedPayment],
    candidates: list[Transaction],
    claimed: set[int],
    today: datetime.date,
) -> PlannedOccurrence:
    payment = payments.get((entry.id, occurrence.date))
    if payment is not None:
        return PlannedOccurrence(entry, occurrence, OccurrenceStatus.PAID, payment=payment)
    suggestions = _suggestions(entry, occurrence.date, candidates, claimed)
    if suggestions:
        # The best candidate is reserved so two occurrences don't suggest the same payment.
        claimed.add(suggestions[0].id)
        return PlannedOccurrence(
            entry,
            occurrence,
            OccurrenceStatus.SUGGESTED,
            suggestions=suggestions,
        )
    status = OccurrenceStatus.LATE if occurrence.date < today else OccurrenceStatus.OPEN
    return PlannedOccurrence(entry, occurrence, status)


def _suggestions(
    entry: PlannedEntry,
    due: datetime.date,
    candidates: list[Transaction],
    claimed: set[int],
) -> list[Transaction]:
    """Transactions that probably pay ``entry`` on ``due``, closest first."""
    unclaimed = [transaction for transaction in candidates if transaction.id not in claimed]
    return _matches(entry, due, unclaimed)[:MAX_SUGGESTIONS]


def _matches(
    entry: PlannedEntry,
    due: datetime.date,
    candidates: list[Transaction],
) -> list[Transaction]:
    """Every transaction that could pay ``entry`` on ``due``, closest first.

    Same direction, amount within 5%, date within 5 days, and the same category when
    both have one (an uncategorized transaction can still match).
    """
    tolerance = entry.amount * AMOUNT_TOLERANCE
    matches = [
        transaction
        for transaction in candidates
        if transaction.direction == entry.direction
        and abs(transaction.amount - entry.amount) <= tolerance
        and abs((transaction.date - due).days) <= DAYS_TOLERANCE
        and (
            entry.category_id is None
            or transaction.category_id is None
            or transaction.category_id == entry.category_id
        )
    ]
    matches.sort(key=lambda transaction: _distance(entry, due, transaction))
    return matches


def _distance(
    entry: PlannedEntry,
    due: datetime.date,
    transaction: Transaction,
) -> tuple[Decimal, int]:
    """How far a transaction is from an occurrence: amount first, then days."""
    return abs(transaction.amount - entry.amount), abs((transaction.date - due).days)
