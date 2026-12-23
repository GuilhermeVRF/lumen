from enum import StrEnum

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models._common import TimestampMixin, str_enum


class CategoryKind(StrEnum):
    """What a category is used for; transfer categories are kept out of totals."""

    EXPENSE = "expense"
    INCOME = "income"
    TRANSFER = "transfer"


class Category(TimestampMixin, Base):
    """A user-defined bucket for transactions."""

    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    color: Mapped[str] = mapped_column(String(7))
    kind: Mapped[CategoryKind] = mapped_column(str_enum(CategoryKind))
