from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Account,
    AccountType,
    Category,
    Direction,
    PluggyItem,
    Transaction,
    TransactionSource,
    TransactionStatus,
    User,
)


def category_named(session: Session, user: User, name: str) -> Category:
    """Load one of ``user``'s categories by name."""
    category = session.scalar(
        select(Category).where(Category.user_id == user.id, Category.name == name)
    )
    assert category is not None, name
    return category


def add_account(
    session: Session,
    user: User,
    name: str,
    kind: AccountType = AccountType.BANK,
) -> Account:
    """Create a Pluggy connection with a single account (no API involved)."""
    item = PluggyItem(
        user_id=user.id,
        pluggy_item_id=f"item-{name}",
        connector_name=name,
        status="UPDATED",
    )
    account = Account(
        user_id=user.id,
        item=item,
        pluggy_account_id=f"account-{name}",
        type=kind,
        name=name,
        currency="BRL",
        balance=Decimal("0"),
    )
    session.add_all([item, account])
    session.flush()
    return account


def add_transaction(
    session: Session,
    user: User,
    *,
    on: date,
    amount: str,
    direction: Direction = Direction.OUT,
    description: str = "Compra",
    category: Category | None = None,
    is_transfer: bool = False,
    source: TransactionSource = TransactionSource.MANUAL,
    account: Account | None = None,
    merchant: str | None = None,
    pluggy_category: tuple[str, str] | None = None,
) -> Transaction:
    """Insert a transaction and flush it so it gets an id."""
    transaction = Transaction(
        user_id=user.id,
        source=source,
        status=TransactionStatus.POSTED,
        date=on,
        description=description,
        amount=Decimal(amount),
        direction=direction,
        category_id=category.id if category else None,
        is_transfer=is_transfer,
        account_id=account.id if account else None,
        merchant_name=merchant,
        pluggy_category_id=pluggy_category[0] if pluggy_category else None,
        pluggy_category=pluggy_category[1] if pluggy_category else None,
    )
    session.add(transaction)
    session.flush()
    return transaction
