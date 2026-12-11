from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.models import RuleField, RuleOperator
from app.schemas.category import CategoryOut

Pattern = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]


class RuleOut(BaseModel):
    """A categorization rule plus how many of the user's transactions it matches."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    field: RuleField
    operator: RuleOperator
    pattern: str
    category: CategoryOut
    mark_as_transfer: bool
    priority: int
    is_active: bool
    match_count: int = 0


class RuleCreate(BaseModel):
    """A new rule; ``apply_to_existing`` recategorizes past transactions right away."""

    field: RuleField = RuleField.DESCRIPTION
    operator: RuleOperator = RuleOperator.CONTAINS
    pattern: Pattern
    category_id: int
    mark_as_transfer: bool = False
    apply_to_existing: bool = True


class RuleUpdate(BaseModel):
    """Partial update of a rule."""

    field: RuleField | None = None
    operator: RuleOperator | None = None
    pattern: Pattern | None = None
    category_id: int | None = None
    mark_as_transfer: bool | None = None
    is_active: bool | None = None


class RuleSaved(BaseModel):
    """A created/updated rule and how many transactions changed category because of it."""

    rule: RuleOut
    recategorized: int


class RuleOrder(BaseModel):
    """Every rule id of the user, in the desired evaluation order."""

    rule_ids: list[int]


class RulePreview(BaseModel):
    """How many transactions a condition would match, with a few examples."""

    match_count: int
    examples: list[str]


class MappingOut(BaseModel):
    """A Pluggy category seen in the user's transactions and where it goes in Lumen."""

    pluggy_category_id: str
    name: str
    parent_name: str | None
    transaction_count: int
    category: CategoryOut | None
    is_custom: bool


class MappingUpdate(BaseModel):
    """Map a Pluggy category to a Lumen category (``None`` leaves them uncategorized)."""

    category_id: int | None


class Recategorized(BaseModel):
    """How many transactions changed after re-running the automation."""

    recategorized: int
