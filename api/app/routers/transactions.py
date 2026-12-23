import base64
from dataclasses import dataclass
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import Select, and_, func, or_, select

from app.deps import CurrentUser, DbSession
from app.models import (
    CategorySource,
    Direction,
    Transaction,
    TransactionSource,
    TransactionStatus,
)
from app.routers.categories import get_owned_category
from app.schemas.transaction import (
    ANNOTATION_FIELDS,
    TransactionCreate,
    TransactionOut,
    TransactionPage,
    TransactionSummary,
    TransactionUpdate,
    TransferFilter,
)
from app.services.categorization import Categorizer
from app.services.export import transactions_csv
from app.services.periods import month_period, parse_month

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@dataclass(frozen=True)
class TransactionFilters:
    """Filters shared by the list and its summary."""

    month: str | None
    direction: Direction | None
    category_id: int | None
    uncategorized: bool
    account_id: int | None
    q: str | None
    transfers: TransferFilter


def transaction_filters(
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
    direction: Direction | None = None,
    category_id: int | None = None,
    uncategorized: bool = False,
    account_id: int | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    transfers: TransferFilter = TransferFilter.INCLUDE,
) -> TransactionFilters:
    """FastAPI dependency reading the filter query parameters."""
    return TransactionFilters(
        month, direction, category_id, uncategorized, account_id, q, transfers
    )


Filters = Annotated[TransactionFilters, Depends(transaction_filters)]


@router.get("", response_model=TransactionPage)
def list_transactions(
    user: CurrentUser,
    session: DbSession,
    filters: Filters,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> TransactionPage:
    """List transactions newest first, with filters and cursor pagination."""
    query = _filtered(select(Transaction), user.id, filters)
    if cursor:
        query = _after_cursor(query, cursor)

    rows = list(
        session.scalars(
            query.order_by(Transaction.date.desc(), Transaction.id.desc()).limit(limit + 1)
        )
    )
    has_more = len(rows) > limit
    page = rows[:limit]
    return TransactionPage(
        items=[TransactionOut.model_validate(row) for row in page],
        next_cursor=_encode_cursor(page[-1]) if has_more else None,
    )


@router.get("/summary", response_model=TransactionSummary)
def summarize_transactions(
    user: CurrentUser,
    session: DbSession,
    filters: Filters,
) -> TransactionSummary:
    """Count and totals of the filtered transactions (transfers stay out of the totals)."""
    counted = Transaction.is_transfer.is_(False)
    income = func.sum(Transaction.amount).filter(counted, Transaction.direction == Direction.IN)
    expense = func.sum(Transaction.amount).filter(counted, Transaction.direction == Direction.OUT)
    outside = func.count().filter(Transaction.is_transfer.is_(True))
    query = _filtered(
        select(func.count(), func.coalesce(income, 0), func.coalesce(expense, 0), outside),
        user.id,
        filters,
    )
    count, income_total, expense_total, outside_count = session.execute(query).one()
    return TransactionSummary(
        count=count,
        income=income_total,
        expense=expense_total,
        outside_totals=outside_count,
    )


@router.get("/export.csv")
def export_transactions(
    user: CurrentUser, session: DbSession, filters: Filters
) -> StreamingResponse:
    """Download the filtered transactions as a spreadsheet-friendly CSV."""
    query = _filtered(select(Transaction), user.id, filters).order_by(
        Transaction.date.desc(),
        Transaction.id.desc(),
    )
    suffix = filters.month or "todas"
    return StreamingResponse(
        transactions_csv(session.scalars(query)),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="lumen-transacoes-{suffix}.csv"'},
    )


@router.post("", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate,
    user: CurrentUser,
    session: DbSession,
) -> Transaction:
    """Create a manual transaction; without a category, rules may pick one."""
    if payload.category_id is not None:
        get_owned_category(session, user.id, payload.category_id)
    transaction = Transaction(
        user_id=user.id,
        source=TransactionSource.MANUAL,
        status=TransactionStatus.POSTED,
        category_source=CategorySource.USER if payload.category_id is not None else None,
        transfer_locked=payload.is_transfer,
        **payload.model_dump(),
    )
    session.add(transaction)
    if payload.category_id is None:
        Categorizer(session, user.id).apply(transaction)
    session.commit()
    session.refresh(transaction)
    return transaction


@router.patch("/{transaction_id}", response_model=TransactionOut)
def update_transaction(
    transaction_id: int,
    payload: TransactionUpdate,
    user: CurrentUser,
    session: DbSession,
) -> Transaction:
    """Edit a transaction. Imported ones only accept category, transfer flag and notes."""
    transaction = _get_owned_transaction(session, user.id, transaction_id)
    changes = payload.model_dump(exclude_unset=True)
    if transaction.source == TransactionSource.PLUGGY and not changes.keys() <= ANNOTATION_FIELDS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Transações importadas do banco só aceitam categoria, observações e "
            "a marcação de fora dos totais.",
        )
    if changes.get("category_id") is not None:
        get_owned_category(session, user.id, changes["category_id"])
    for field, value in changes.items():
        if value is None and field not in {"category_id", "notes"}:
            continue
        setattr(transaction, field, value)
    # Choices made by hand are final: the automation never overwrites them again.
    if "category_id" in changes:
        transaction.category_source = CategorySource.USER
    if changes.get("is_transfer") is not None:
        transaction.transfer_locked = True
    session.commit()
    session.refresh(transaction)
    return transaction


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(transaction_id: int, user: CurrentUser, session: DbSession) -> None:
    """Delete a manual transaction (imported ones come back on the next sync)."""
    transaction = _get_owned_transaction(session, user.id, transaction_id)
    if transaction.source != TransactionSource.MANUAL:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Só lançamentos manuais podem ser apagados. Marque como fora dos totais.",
        )
    session.delete(transaction)
    session.commit()


def _filtered[*Ts](
    query: Select[*Ts],
    user_id: int,
    filters: TransactionFilters,
) -> Select[*Ts]:
    query = query.where(Transaction.user_id == user_id)
    if filters.month:
        query = _filter_month(query, filters.month)
    if filters.direction:
        query = query.where(Transaction.direction == filters.direction)
    if filters.category_id is not None:
        query = query.where(Transaction.category_id == filters.category_id)
    if filters.uncategorized:
        query = query.where(Transaction.category_id.is_(None))
    if filters.account_id is not None:
        query = query.where(Transaction.account_id == filters.account_id)
    if filters.q:
        pattern = f"%{_escape_like(filters.q)}%"
        query = query.where(
            Transaction.description.ilike(pattern, escape="\\")
            | Transaction.merchant_name.ilike(pattern, escape="\\")
        )
    return _filter_transfers(query, filters.transfers)


def _filter_month[*Ts](query: Select[*Ts], month: str) -> Select[*Ts]:
    try:
        period = month_period(parse_month(month))
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Mês inválido.") from error
    return query.where(Transaction.date.between(period.start, period.end))


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _filter_transfers[*Ts](query: Select[*Ts], transfers: TransferFilter) -> Select[*Ts]:
    if transfers == TransferFilter.EXCLUDE:
        return query.where(Transaction.is_transfer.is_(False))
    if transfers == TransferFilter.ONLY:
        return query.where(Transaction.is_transfer.is_(True))
    return query


def _after_cursor(query: Select[Transaction], cursor: str) -> Select[Transaction]:
    cursor_date, cursor_id = _decode_cursor(cursor)
    return query.where(
        or_(
            Transaction.date < cursor_date,
            and_(Transaction.date == cursor_date, Transaction.id < cursor_id),
        )
    )


def _encode_cursor(transaction: Transaction) -> str:
    raw = f"{transaction.date.isoformat()}|{transaction.id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_cursor(cursor: str) -> tuple[date, int]:
    try:
        date_text, id_text = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        return date.fromisoformat(date_text), int(id_text)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Cursor inválido.") from error


def _get_owned_transaction(session: DbSession, user_id: int, transaction_id: int) -> Transaction:
    transaction = session.scalar(
        select(Transaction).where(Transaction.id == transaction_id, Transaction.user_id == user_id)
    )
    if transaction is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transação não encontrada.")
    return transaction
