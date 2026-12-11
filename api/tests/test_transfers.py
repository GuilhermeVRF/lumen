from datetime import date

from sqlalchemy.orm import Session

from app.models import AccountType, CategorySource, Direction, TransactionSource, User
from app.services.transfers import match_internal_transfers
from tests.factories import add_account, add_transaction, category_named

SINCE = date(2026, 11, 1)


def test_should_pair_single_outflow_with_single_inflow_in_another_account(
    session: Session,
    user: User,
) -> None:
    itau = add_account(session, user, "itau")
    nubank = add_account(session, user, "nubank")
    pix_out = add_transaction(
        session,
        user,
        on=date(2026, 12, 3),
        amount="500",
        source=TransactionSource.PLUGGY,
        account=itau,
    )
    pix_in = add_transaction(
        session,
        user,
        on=date(2026, 12, 4),
        amount="500",
        direction=Direction.IN,
        source=TransactionSource.PLUGGY,
        account=nubank,
    )

    pairs = match_internal_transfers(session, user.id, SINCE)

    assert pairs == 1
    for transaction in (pix_out, pix_in):
        assert transaction.is_transfer is True
        assert transaction.category_source == CategorySource.TRANSFER
        assert transaction.category_id == category_named(session, user, "Transferência").id


def test_should_pair_checking_side_of_a_card_bill(session: Session, user: User) -> None:
    checking = add_account(session, user, "itau")
    card = add_account(session, user, "card", AccountType.CREDIT)
    bill_out = add_transaction(
        session,
        user,
        on=date(2026, 12, 5),
        amount="1980.12",
        source=TransactionSource.PLUGGY,
        account=checking,
    )
    add_transaction(
        session,
        user,
        on=date(2026, 12, 5),
        amount="1980.12",
        direction=Direction.IN,
        source=TransactionSource.PLUGGY,
        account=card,
        is_transfer=True,
    )

    match_internal_transfers(session, user.id, SINCE)

    assert bill_out.is_transfer is True


def test_should_not_pair_when_counterpart_is_ambiguous(session: Session, user: User) -> None:
    itau = add_account(session, user, "itau")
    nubank = add_account(session, user, "nubank")
    inter = add_account(session, user, "inter")
    outflow = add_transaction(
        session,
        user,
        on=date(2026, 12, 3),
        amount="50",
        source=TransactionSource.PLUGGY,
        account=itau,
    )
    for account in (nubank, inter):
        add_transaction(
            session,
            user,
            on=date(2026, 12, 3),
            amount="50",
            direction=Direction.IN,
            source=TransactionSource.PLUGGY,
            account=account,
        )

    assert match_internal_transfers(session, user.id, SINCE) == 0
    assert outflow.is_transfer is False


def test_should_not_pair_same_account_or_distant_dates(session: Session, user: User) -> None:
    itau = add_account(session, user, "itau")
    nubank = add_account(session, user, "nubank")
    add_transaction(
        session,
        user,
        on=date(2026, 12, 1),
        amount="80",
        source=TransactionSource.PLUGGY,
        account=itau,
    )
    add_transaction(
        session,
        user,
        on=date(2026, 12, 1),
        amount="80",
        direction=Direction.IN,
        source=TransactionSource.PLUGGY,
        account=itau,
    )
    add_transaction(
        session,
        user,
        on=date(2026, 12, 9),
        amount="80",
        direction=Direction.IN,
        source=TransactionSource.PLUGGY,
        account=nubank,
    )

    assert match_internal_transfers(session, user.id, SINCE) == 0


def test_should_leave_user_edited_rows_alone(session: Session, user: User) -> None:
    itau = add_account(session, user, "itau")
    nubank = add_account(session, user, "nubank")
    outflow = add_transaction(
        session,
        user,
        on=date(2026, 12, 3),
        amount="300",
        source=TransactionSource.PLUGGY,
        account=itau,
    )
    outflow.transfer_locked = True
    add_transaction(
        session,
        user,
        on=date(2026, 12, 3),
        amount="300",
        direction=Direction.IN,
        source=TransactionSource.PLUGGY,
        account=nubank,
    )

    assert match_internal_transfers(session, user.id, SINCE) == 0
