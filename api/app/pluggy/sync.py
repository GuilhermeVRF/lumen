"""Copy Pluggy data into Lumen: items, accounts and transactions."""

import datetime
import logging
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Account, PluggyCategory, PluggyItem, Transaction, TransactionSource, User
from app.pluggy.client import PluggyClient, PluggyError
from app.pluggy.normalize import (
    NormalizedTransaction,
    normalize_account,
    normalize_transaction,
)
from app.pluggy.schemas import PluggyItemData, PluggyTransactionData
from app.services.categorization import Categorizer
from app.services.transfers import match_internal_transfers

logger = logging.getLogger(__name__)

# How far back a routine sync re-reads by transaction date, to pick up status changes
# (PENDING -> POSTED) and deletions that a lost webhook would have announced.
RECENT_WINDOW_DAYS = 30
# Overlap when re-reading by creation time, so a clock difference never skips rows.
CREATED_AT_OVERLAP = datetime.timedelta(days=1)
# Pluggy's category tree rarely changes; refresh it at most this often.
CATEGORY_TREE_MAX_AGE = datetime.timedelta(days=30)


class ItemOwnedByAnotherUserError(Exception):
    """Raised when registering a Pluggy item that is already linked to someone else."""


@dataclass
class SyncResult:
    """What one sync changed."""

    created: int = 0
    updated: int = 0
    deleted: int = 0
    skipped: int = 0
    accounts: int = 0
    errors: list[str] = field(default_factory=list)

    def add(self, outcome: str) -> None:
        """Count one transaction outcome (``created``/``updated``/``skipped``)."""
        setattr(self, outcome, getattr(self, outcome) + 1)


def register_item(
    session: Session,
    client: PluggyClient,
    user: User,
    pluggy_item_id: str,
) -> tuple[PluggyItem, SyncResult]:
    """Link a Pluggy item to ``user`` and import everything it has (up to 12 months).

    Registering an item that is already linked to the same user just syncs it again.

    Raises:
        ItemOwnedByAnotherUserError: If the item belongs to a different Lumen user.
        PluggyError: If Pluggy doesn't know the item (404) or another API error happens.
    """
    item = session.scalar(select(PluggyItem).where(PluggyItem.pluggy_item_id == pluggy_item_id))
    if item is not None and item.user_id != user.id:
        raise ItemOwnedByAnotherUserError(pluggy_item_id)

    data = client.get_item(pluggy_item_id)
    if item is None:
        item = PluggyItem(user_id=user.id, pluggy_item_id=pluggy_item_id)
        session.add(item)
    _apply_item_data(item, data)
    session.flush()
    return item, sync_item(session, client, item, full=item.last_synced_at is None)


def sync_item(
    session: Session,
    client: PluggyClient,
    item: PluggyItem,
    *,
    full: bool = False,
) -> SyncResult:
    """Refresh an item from Pluggy and commit.

    A full sync reads every transaction Pluggy has. A routine sync reads the last
    ``RECENT_WINDOW_DAYS`` by date (catching updates and deletions) plus everything
    created at Pluggy since the previous sync (catching late, back-dated rows).
    """
    started_at = datetime.datetime.now(datetime.UTC)
    result = SyncResult()
    _apply_item_data(item, client.get_item(item.pluggy_item_id))
    ensure_pluggy_categories(session, client)

    for account in _sync_accounts(session, client, item):
        result.accounts += 1
        if full:
            _import(session, account, client.iter_transactions(account.pluggy_account_id), result)
            continue
        window_start = started_at.date() - datetime.timedelta(days=RECENT_WINDOW_DAYS)
        seen = _import(
            session,
            account,
            client.iter_transactions(account.pluggy_account_id, date_from=window_start),
            result,
        )
        if _can_trust_absence(item, seen):
            result.deleted += _delete_missing(session, account, window_start, seen)
        if item.last_synced_at is not None:
            _import(
                session,
                account,
                client.iter_transactions(
                    account.pluggy_account_id,
                    created_at_from=item.last_synced_at - CREATED_AT_OVERLAP,
                ),
                result,
            )

    item.last_synced_at = started_at
    session.commit()
    since = datetime.date.min if full else _recent_start()
    match_internal_transfers(session, item.user_id, since)
    logger.info(
        "Synced item %s: %s accounts, %s created, %s updated, %s deleted",
        item.pluggy_item_id,
        result.accounts,
        result.created,
        result.updated,
        result.deleted,
    )
    return result


def ensure_pluggy_categories(session: Session, client: PluggyClient) -> None:
    """Store Pluggy's category tree if missing or older than ``CATEGORY_TREE_MAX_AGE``.

    Failing to fetch it is not fatal: categorization then falls back to the category
    name carried by each transaction.
    """
    oldest = session.scalar(select(func.min(PluggyCategory.fetched_at)))
    now = datetime.datetime.now(datetime.UTC)
    if oldest is not None and now - oldest < CATEGORY_TREE_MAX_AGE:
        return
    try:
        categories = client.list_categories()
    except PluggyError:
        logger.warning("Could not fetch Pluggy categories; using names on transactions")
        return
    for data in categories:
        session.merge(
            PluggyCategory(
                id=data.id,
                description=data.description,
                description_translated=data.description_translated,
                parent_id=data.parent_id,
                fetched_at=now,
            )
        )
    session.flush()


def refresh_item_status(session: Session, client: PluggyClient, item: PluggyItem) -> None:
    """Update only the item's status fields (used for error/waiting events) and commit."""
    _apply_item_data(item, client.get_item(item.pluggy_item_id))
    session.commit()


def import_created(session: Session, client: PluggyClient, link: str) -> SyncResult:
    """Import the transactions behind a ``transactions/created`` link and commit."""
    result = SyncResult()
    accounts: dict[str, Account | None] = {}
    for data in client.iter_transactions_from_link(link):
        account = _account_for(session, data.account_id, accounts)
        if account is None:
            result.skipped += 1
            continue
        _import(session, account, [data], result)
    session.commit()
    _match_transfers_of(session, accounts)
    return result


def apply_updated(
    session: Session,
    client: PluggyClient,
    pluggy_account_id: str,
    transaction_ids: Sequence[str],
) -> SyncResult:
    """Re-fetch the transactions of a ``transactions/updated`` event and commit."""
    result = SyncResult()
    account = _account_for(session, pluggy_account_id, {})
    if account is not None:
        _import(
            session,
            account,
            client.iter_transactions_by_ids(pluggy_account_id, transaction_ids),
            result,
        )
    session.commit()
    _match_transfers_of(session, {pluggy_account_id: account})
    return result


def apply_deleted(session: Session, transaction_ids: Sequence[str]) -> int:
    """Delete the transactions of a ``transactions/deleted`` event and commit.

    Idempotent: Pluggy may announce a deletion and later recreate the row, which then
    arrives through ``transactions/created`` like any new one.
    """
    removed = session.scalars(
        delete(Transaction)
        .where(Transaction.pluggy_transaction_id.in_(transaction_ids))
        .returning(Transaction.id)
    ).all()
    session.commit()
    return len(removed)


def _apply_item_data(item: PluggyItem, data: PluggyItemData) -> None:
    item.connector_id = data.connector.id
    item.connector_name = data.connector.name
    item.connector_image_url = data.connector.image_url
    item.connector_color = data.connector.primary_color
    item.status = data.status
    item.execution_status = data.execution_status
    item.error_code = data.error.code if data.error else None
    item.error_message = data.error.message if data.error else None
    item.consent_expires_at = data.consent_expires_at
    item.pluggy_updated_at = data.last_updated_at


def _sync_accounts(session: Session, client: PluggyClient, item: PluggyItem) -> list[Account]:
    by_pluggy_id = {account.pluggy_account_id: account for account in item.accounts}
    synced: list[Account] = []
    for data in client.list_accounts(item.pluggy_item_id):
        normalized = normalize_account(data)
        if normalized is None:
            continue
        account = by_pluggy_id.get(normalized.pluggy_account_id)
        if account is None:
            account = Account(user_id=item.user_id, item=item)
            session.add(account)
        for name, value in vars(normalized).items():
            setattr(account, name, value)
        synced.append(account)
    session.flush()
    return synced


def _import(
    session: Session,
    account: Account,
    transactions: Iterable[PluggyTransactionData],
    result: SyncResult,
) -> set[str]:
    """Upsert transactions into ``account``; returns the Pluggy ids that were seen."""
    timezone = get_settings().timezone
    categorizer = Categorizer(session, account.user_id)
    seen: set[str] = set()
    for data in transactions:
        seen.add(data.id)
        normalized = normalize_transaction(data, timezone)
        if normalized is None:
            result.add("skipped")
            continue
        outcome, transaction = _upsert(session, account, normalized)
        categorizer.apply(transaction)
        result.add(outcome)
    session.flush()
    return seen


def _upsert(
    session: Session,
    account: Account,
    data: NormalizedTransaction,
) -> tuple[str, Transaction]:
    """Insert or refresh one row; user annotations (category, notes, transfer) are kept."""
    transaction = session.scalar(
        select(Transaction).where(Transaction.pluggy_transaction_id == data.pluggy_transaction_id)
    )
    if transaction is None:
        transaction = Transaction(
            user_id=account.user_id,
            account_id=account.id,
            source=TransactionSource.PLUGGY,
            is_transfer=data.suggested_transfer,
            **_bank_fields(data),
        )
        session.add(transaction)
        return "created", transaction
    for name, value in _bank_fields(data).items():
        setattr(transaction, name, value)
    return "updated", transaction


def _bank_fields(data: NormalizedTransaction) -> dict[str, object]:
    return {
        "pluggy_transaction_id": data.pluggy_transaction_id,
        "date": data.date,
        "description": data.description,
        "amount": data.amount,
        "direction": data.direction,
        "status": data.status,
        "pluggy_category_id": data.pluggy_category_id,
        "pluggy_category": data.pluggy_category,
        "merchant_name": data.merchant_name,
        "operation_type": data.operation_type,
    }


def _can_trust_absence(item: PluggyItem, seen: set[str]) -> bool:
    """Whether a row missing from Pluggy's answer really means it was deleted.

    An item in error (an expired authorization, for one) answers with empty lists, so
    absence only counts when the item is healthy and the window returned something.
    """
    return item.status == "UPDATED" and bool(seen)


def _delete_missing(
    session: Session,
    account: Account,
    window_start: datetime.date,
    seen: set[str],
) -> int:
    """Delete local rows inside the re-read window that Pluggy no longer returns.

    The first day of the window is skipped: Pluggy filters by UTC date and Lumen stores
    the Brazilian date, so rows on that boundary may legitimately fall outside the query.
    """
    stale = select(Transaction.id).where(
        Transaction.account_id == account.id,
        Transaction.date > window_start,
        Transaction.pluggy_transaction_id.not_in(seen),
    )
    removed = session.scalars(
        delete(Transaction).where(Transaction.id.in_(stale)).returning(Transaction.id)
    ).all()
    return len(removed)


def _recent_start() -> datetime.date:
    today = datetime.datetime.now(datetime.UTC).date()
    return today - datetime.timedelta(days=RECENT_WINDOW_DAYS)


def _match_transfers_of(session: Session, accounts: dict[str, Account | None]) -> None:
    for user_id in {account.user_id for account in accounts.values() if account is not None}:
        match_internal_transfers(session, user_id, _recent_start())


def _account_for(
    session: Session,
    pluggy_account_id: str,
    cache: dict[str, Account | None],
) -> Account | None:
    if pluggy_account_id not in cache:
        cache[pluggy_account_id] = session.scalar(
            select(Account).where(Account.pluggy_account_id == pluggy_account_id)
        )
    return cache[pluggy_account_id]
