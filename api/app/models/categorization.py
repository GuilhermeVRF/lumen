import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models._common import TimestampMixin, str_enum
from app.models.category import Category


class PluggyCategory(Base):
    """Pluggy's category tree (shared by every user), refreshed from ``GET /categories``."""

    __tablename__ = "pluggy_categories"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    description: Mapped[str] = mapped_column(String(160))
    description_translated: Mapped[str | None] = mapped_column(String(160))
    parent_id: Mapped[str | None] = mapped_column(String(16))
    fetched_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )


class CategoryMapping(TimestampMixin, Base):
    """The user's choice of Lumen category for a Pluggy category.

    ``category_id`` ``None`` means "leave these uncategorized", overriding the default.
    """

    __tablename__ = "category_mappings"
    __table_args__ = (UniqueConstraint("user_id", "pluggy_category_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    pluggy_category_id: Mapped[str] = mapped_column(String(16))
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="CASCADE"),
    )


class RuleField(StrEnum):
    """Which text of a transaction a rule looks at."""

    DESCRIPTION = "description"
    MERCHANT = "merchant"


class RuleOperator(StrEnum):
    """How a rule compares its pattern (always case- and accent-insensitive)."""

    CONTAINS = "contains"
    STARTS_WITH = "starts_with"
    EQUALS = "equals"


class CategoryRule(TimestampMixin, Base):
    """Rule "when <field> <operator> <pattern>, use <category>", run before any mapping."""

    __tablename__ = "category_rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    field: Mapped[RuleField] = mapped_column(str_enum(RuleField))
    operator: Mapped[RuleOperator] = mapped_column(str_enum(RuleOperator))
    pattern: Mapped[str] = mapped_column(String(120))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    mark_as_transfer: Mapped[bool] = mapped_column(default=False)
    # Lower runs first; the first matching rule wins.
    priority: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())

    category: Mapped[Category] = relationship(lazy="joined")
