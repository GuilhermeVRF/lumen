from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Category,
    Direction,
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
    )
    session.add(transaction)
    session.flush()
    return transaction
