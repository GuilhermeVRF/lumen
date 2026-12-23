import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.deps import CurrentUser, DbSession
from app.models import CategoryBudget, Direction, PlannedEntry, PlannedPayment, Transaction
from app.routers.categories import get_owned_category
from app.schemas.category import CategoryOut
from app.schemas.planning import (
    BudgetOut,
    BudgetUpdate,
    OccurrenceOut,
    PaymentOut,
    PaymentRequest,
    PlannedEntryCreate,
    PlannedEntryOut,
    PlannedEntryUpdate,
    PlanningMonth,
    PlanningTotals,
    TransactionBrief,
)
from app.services.periods import month_period, parse_month
from app.services.planning import (
    ZERO,
    PlannedOccurrence,
    budgets_for,
    occurrences_in,
    schedule_of,
)
from app.services.recurrence import is_occurrence, next_occurrence

router = APIRouter(prefix="/api", tags=["planning"])

MonthParam = Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")]


@router.get("/planned-entries", response_model=list[PlannedEntryOut])
def list_entries(user: CurrentUser, session: DbSession) -> list[PlannedEntryOut]:
    """Every planned entry with its next due date."""
    entries = session.scalars(
        select(PlannedEntry).where(PlannedEntry.user_id == user.id).order_by(PlannedEntry.name)
    )
    return [_entry_out(entry) for entry in entries]


@router.post("/planned-entries", response_model=PlannedEntryOut, status_code=201)
def create_entry(
    payload: PlannedEntryCreate,
    user: CurrentUser,
    session: DbSession,
) -> PlannedEntryOut:
    """Plan a bill or an income."""
    if payload.category_id is not None:
        get_owned_category(session, user.id, payload.category_id)
    entry = PlannedEntry(user_id=user.id, **payload.model_dump())
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return _entry_out(entry)


@router.patch("/planned-entries/{entry_id}", response_model=PlannedEntryOut)
def update_entry(
    entry_id: int,
    payload: PlannedEntryUpdate,
    user: CurrentUser,
    session: DbSession,
) -> PlannedEntryOut:
    """Change an entry; every future occurrence follows the new rule."""
    entry = _get_owned_entry(session, user.id, entry_id)
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("category_id") is not None:
        get_owned_category(session, user.id, changes["category_id"])
    nullable = {"category_id", "count", "until", "notes"}
    for field, value in changes.items():
        if value is None and field not in nullable:
            continue
        setattr(entry, field, value)
    if entry.count is not None and entry.until is not None:
        session.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Escolha um fim: número de vezes ou data final, não os dois.",
        )
    session.commit()
    session.refresh(entry)
    return _entry_out(entry)


@router.delete("/planned-entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(entry_id: int, user: CurrentUser, session: DbSession) -> None:
    """Delete an entry and its payment records (transactions stay)."""
    session.delete(_get_owned_entry(session, user.id, entry_id))
    session.commit()


@router.get("/planning", response_model=PlanningMonth)
def planning_month(
    user: CurrentUser, session: DbSession, month: MonthParam = None
) -> PlanningMonth:
    """Occurrences of a month with their status and payment suggestions."""
    today = datetime.date.today()
    month_start = _month_start(month, today)
    items = occurrences_in(session, user.id, month_period(month_start), today)
    return PlanningMonth(
        month=month_start.strftime("%Y-%m"),
        totals=_totals(items),
        occurrences=[_occurrence_out(item) for item in items],
    )


@router.put(
    "/planned-entries/{entry_id}/occurrences/{occurrence_date}/payment",
    status_code=status.HTTP_204_NO_CONTENT,
)
def mark_paid(
    entry_id: int,
    occurrence_date: datetime.date,
    payload: PaymentRequest,
    user: CurrentUser,
    session: DbSession,
) -> None:
    """Mark an occurrence paid by a transaction, or by hand (``transaction_id`` null)."""
    entry = _get_owned_entry(session, user.id, entry_id)
    if not is_occurrence(schedule_of(entry), occurrence_date):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Essa data não é um vencimento da conta.")
    if payload.transaction_id is not None:
        _get_owned_transaction(session, user.id, payload.transaction_id)

    payment = session.scalar(
        select(PlannedPayment).where(
            PlannedPayment.planned_entry_id == entry.id,
            PlannedPayment.occurrence_date == occurrence_date,
        )
    )
    if payment is None:
        payment = PlannedPayment(
            user_id=user.id,
            planned_entry_id=entry.id,
            occurrence_date=occurrence_date,
        )
        session.add(payment)
    payment.transaction_id = payload.transaction_id
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Essa transação já paga outra conta planejada.",
        ) from error


@router.delete(
    "/planned-entries/{entry_id}/occurrences/{occurrence_date}/payment",
    status_code=status.HTTP_204_NO_CONTENT,
)
def unmark_paid(
    entry_id: int,
    occurrence_date: datetime.date,
    user: CurrentUser,
    session: DbSession,
) -> None:
    """Undo a reconciliation."""
    entry = _get_owned_entry(session, user.id, entry_id)
    payment = session.scalar(
        select(PlannedPayment).where(
            PlannedPayment.planned_entry_id == entry.id,
            PlannedPayment.occurrence_date == occurrence_date,
        )
    )
    if payment is not None:
        session.delete(payment)
        session.commit()


@router.get("/budgets", response_model=list[BudgetOut])
def list_budgets(
    user: CurrentUser, session: DbSession, month: MonthParam = None
) -> list[BudgetOut]:
    """Monthly limits with what was spent and what is still planned in the month."""
    today = datetime.date.today()
    rows = budgets_for(session, user.id, _month_start(month, today), today)
    return [
        BudgetOut(
            category=CategoryOut.model_validate(budget.category),
            monthly_limit=budget.monthly_limit,
            spent=spent,
            planned_remaining=planned,
        )
        for budget, spent, planned in rows
    ]


@router.put("/budgets/{category_id}", response_model=BudgetOut)
def set_budget(
    category_id: int,
    payload: BudgetUpdate,
    user: CurrentUser,
    session: DbSession,
) -> BudgetOut:
    """Create or change a category's monthly limit."""
    get_owned_category(session, user.id, category_id)
    budget = session.scalar(
        select(CategoryBudget).where(
            CategoryBudget.user_id == user.id,
            CategoryBudget.category_id == category_id,
        )
    )
    if budget is None:
        budget = CategoryBudget(user_id=user.id, category_id=category_id)
        session.add(budget)
    budget.monthly_limit = payload.monthly_limit
    session.commit()
    session.refresh(budget)
    return next(item for item in list_budgets(user, session) if item.category.id == category_id)


@router.delete("/budgets/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(category_id: int, user: CurrentUser, session: DbSession) -> None:
    """Remove a category's limit."""
    budget = session.scalar(
        select(CategoryBudget).where(
            CategoryBudget.user_id == user.id,
            CategoryBudget.category_id == category_id,
        )
    )
    if budget is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Orçamento não encontrado.")
    session.delete(budget)
    session.commit()


def _entry_out(entry: PlannedEntry) -> PlannedEntryOut:
    next_date = next_occurrence(schedule_of(entry), datetime.date.today())
    return PlannedEntryOut.model_validate(entry).model_copy(update={"next_occurrence": next_date})


def _occurrence_out(item: PlannedOccurrence) -> OccurrenceOut:
    payment = None
    if item.payment is not None:
        transaction = item.payment.transaction
        payment = PaymentOut(transaction=_brief(transaction) if transaction else None)
    return OccurrenceOut(
        entry_id=item.entry.id,
        name=item.entry.name,
        amount=item.entry.amount,
        direction=item.entry.direction,
        category=CategoryOut.model_validate(item.entry.category) if item.entry.category else None,
        frequency=item.entry.frequency,
        date=item.occurrence.date,
        index=item.occurrence.index,
        total=item.entry.count,
        status=item.status.value,
        payment=payment,
        suggestions=[_brief(transaction) for transaction in item.suggestions],
    )


def _brief(transaction: Transaction) -> TransactionBrief:
    brief = TransactionBrief.model_validate(transaction)
    return brief.model_copy(
        update={"account_name": transaction.account.name if transaction.account else None}
    )


def _totals(items: list[PlannedOccurrence]) -> PlanningTotals:
    def total(direction: Direction, *, settled: bool | None = None) -> Decimal:
        return sum(
            (
                item.entry.amount
                for item in items
                if item.entry.direction == direction
                and (settled is None or item.is_settled == settled)
            ),
            ZERO,
        )

    return PlanningTotals(
        planned_expense=total(Direction.OUT),
        settled_expense=total(Direction.OUT, settled=True),
        open_expense=total(Direction.OUT, settled=False),
        planned_income=total(Direction.IN),
        settled_income=total(Direction.IN, settled=True),
    )


def _month_start(month: str | None, today: datetime.date) -> datetime.date:
    try:
        return parse_month(month) if month else today.replace(day=1)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Mês inválido.") from error


def _get_owned_entry(session: DbSession, user_id: int, entry_id: int) -> PlannedEntry:
    entry = session.scalar(
        select(PlannedEntry).where(PlannedEntry.id == entry_id, PlannedEntry.user_id == user_id)
    )
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conta planejada não encontrada.")
    return entry


def _get_owned_transaction(session: DbSession, user_id: int, transaction_id: int) -> Transaction:
    transaction = session.scalar(
        select(Transaction).where(Transaction.id == transaction_id, Transaction.user_id == user_id)
    )
    if transaction is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transação não encontrada.")
    return transaction
