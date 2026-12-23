import datetime
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AccountType, Direction, Transaction, TransactionStatus, User
from app.pluggy.client import PluggyClient
from app.pluggy.sync import (
    ItemOwnedByAnotherUserError,
    apply_deleted,
    apply_updated,
    import_created,
    register_item,
    sync_item,
)
from tests.factories import category_named
from tests.fake_pluggy import (
    BANK_ACCOUNT_ID,
    BASE_URL,
    CARD_ACCOUNT_ID,
    ITEM_ID,
    FakePluggy,
    item_payload,
    transaction,
)


def _by_pluggy_id(session: Session, pluggy_id: str) -> Transaction:
    row = session.scalar(select(Transaction).where(Transaction.pluggy_transaction_id == pluggy_id))
    assert row is not None, pluggy_id
    return row


def _count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Transaction)) or 0


def _recent(day_offset: int = 2) -> str:
    """An ISO timestamp inside the routine sync window."""
    day = datetime.datetime.now(datetime.UTC).date() - datetime.timedelta(days=day_offset)
    return f"{day.isoformat()}T00:00:00.000Z"


def test_should_import_item_accounts_and_transactions(
    session: Session,
    pluggy: PluggyClient,
    user: User,
) -> None:
    item, result = register_item(session, pluggy, user, ITEM_ID)

    assert item.connector_name == "Nubank"
    assert {account.type for account in item.accounts} == {AccountType.BANK, AccountType.CREDIT}
    assert (result.created, result.skipped) == (4, 1)
    rent = _by_pluggy_id(session, "tx-rent")
    assert (rent.amount, rent.direction) == (Decimal("2200.00"), Direction.OUT)
    assert rent.user_id == user.id
    assert _by_pluggy_id(session, "tx-bill").is_transfer is True
    assert _by_pluggy_id(session, "tx-ifood").date == datetime.date(2026, 12, 5)


def test_should_not_duplicate_when_registering_again(
    session: Session,
    pluggy: PluggyClient,
    user: User,
) -> None:
    register_item(session, pluggy, user, ITEM_ID)

    register_item(session, pluggy, user, ITEM_ID)

    assert _count(session) == 4


def test_should_refuse_item_linked_to_another_user(
    session: Session,
    pluggy: PluggyClient,
    user: User,
    other_user: User,
) -> None:
    register_item(session, pluggy, other_user, ITEM_ID)

    with pytest.raises(ItemOwnedByAnotherUserError):
        register_item(session, pluggy, user, ITEM_ID)


def test_should_update_bank_fields_but_keep_user_annotations(
    session: Session,
    pluggy: PluggyClient,
    fake_pluggy: FakePluggy,
    user: User,
) -> None:
    fake_pluggy.transactions[CARD_ACCOUNT_ID][0]["date"] = _recent()
    item, _ = register_item(session, pluggy, user, ITEM_ID)
    ifood = _by_pluggy_id(session, "tx-ifood")
    ifood.category_id = category_named(session, user, "Alimentação").id
    ifood.notes = "Jantar"
    session.commit()
    fake_pluggy.transactions[CARD_ACCOUNT_ID][0]["status"] = "POSTED"

    sync_item(session, pluggy, item)

    session.refresh(ifood)
    assert ifood.status == TransactionStatus.POSTED
    assert ifood.notes == "Jantar"
    assert ifood.category is not None and ifood.category.name == "Alimentação"


def test_should_delete_rows_missing_from_recent_window(
    session: Session,
    pluggy: PluggyClient,
    fake_pluggy: FakePluggy,
    user: User,
) -> None:
    fake_pluggy.transactions[BANK_ACCOUNT_ID] = [
        transaction("tx-a", BANK_ACCOUNT_ID, amount=-10, kind="DEBIT", date=_recent()),
        transaction("tx-b", BANK_ACCOUNT_ID, amount=-20, kind="DEBIT", date=_recent()),
    ]
    item, _ = register_item(session, pluggy, user, ITEM_ID)
    fake_pluggy.transactions[BANK_ACCOUNT_ID].pop()

    result = sync_item(session, pluggy, item)

    assert result.deleted == 1
    assert (
        session.scalar(select(Transaction).where(Transaction.pluggy_transaction_id == "tx-b"))
        is None
    )


def test_should_keep_data_when_item_answers_empty_because_of_error(
    session: Session,
    pluggy: PluggyClient,
    fake_pluggy: FakePluggy,
    user: User,
) -> None:
    fake_pluggy.transactions[BANK_ACCOUNT_ID] = [
        transaction("tx-a", BANK_ACCOUNT_ID, amount=-10, kind="DEBIT", date=_recent()),
    ]
    item, _ = register_item(session, pluggy, user, ITEM_ID)
    fake_pluggy.items[ITEM_ID] = item_payload(status="LOGIN_ERROR")
    fake_pluggy.transactions[BANK_ACCOUNT_ID] = []

    result = sync_item(session, pluggy, item)

    assert result.deleted == 0
    assert item.status == "LOGIN_ERROR"
    assert item.error_code == "USER_AUTHORIZATION_EXPIRED"
    _by_pluggy_id(session, "tx-a")


def test_should_apply_webhook_changes(
    session: Session,
    pluggy: PluggyClient,
    fake_pluggy: FakePluggy,
    user: User,
) -> None:
    register_item(session, pluggy, user, ITEM_ID)
    fake_pluggy.transactions[BANK_ACCOUNT_ID].append(
        transaction("tx-new", BANK_ACCOUNT_ID, amount=-15, kind="DEBIT", description="Uber")
    )
    fake_pluggy.transactions[BANK_ACCOUNT_ID][1]["description"] = "Aluguel dezembro"

    created = import_created(
        session,
        pluggy,
        f"{BASE_URL}/v2/transactions?accountId={BANK_ACCOUNT_ID}&createdAtFrom=2026-12-10",
    )
    updated = apply_updated(session, pluggy, BANK_ACCOUNT_ID, ["tx-rent"])
    deleted = apply_deleted(session, ["tx-salary", "tx-unknown"])

    assert created.created == 1
    assert updated.updated == 1
    assert deleted == 1
    assert _by_pluggy_id(session, "tx-rent").description == "Aluguel dezembro"
    assert _by_pluggy_id(session, "tx-new").description == "Uber"
