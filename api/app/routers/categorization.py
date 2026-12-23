from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select

from app.deps import CurrentUser, DbSession
from app.models import (
    Category,
    CategoryMapping,
    CategoryRule,
    PluggyCategory,
    RuleField,
    RuleOperator,
    Transaction,
)
from app.routers.categories import get_owned_category
from app.schemas.categorization import (
    MappingOut,
    MappingUpdate,
    Recategorized,
    RuleCreate,
    RuleOrder,
    RuleOut,
    RulePreview,
    RuleSaved,
    RuleUpdate,
)
from app.schemas.category import CategoryOut
from app.services.categorization import Categorizer, recategorize, rule_matches, text_matches

router = APIRouter(prefix="/api", tags=["categorization"])

PREVIEW_EXAMPLES = 5


@router.get("/category-rules", response_model=list[RuleOut])
def list_rules(user: CurrentUser, session: DbSession) -> list[RuleOut]:
    """The user's rules in evaluation order, with how many transactions each matches."""
    rules = list(
        session.scalars(
            select(CategoryRule)
            .where(CategoryRule.user_id == user.id)
            .order_by(CategoryRule.priority, CategoryRule.id)
        )
    )
    transactions = _user_transactions(session, user.id)
    return [
        RuleOut.model_validate(rule).model_copy(
            update={"match_count": sum(rule_matches(rule, item) for item in transactions)}
        )
        for rule in rules
    ]


@router.get("/category-rules/preview", response_model=RulePreview)
def preview_rule(
    user: CurrentUser,
    session: DbSession,
    pattern: Annotated[str, Query(min_length=2, max_length=120)],
    field: RuleField = RuleField.DESCRIPTION,
    operator: RuleOperator = RuleOperator.CONTAINS,
) -> RulePreview:
    """How many existing transactions a condition matches, before saving it as a rule."""
    matches = [
        item
        for item in _user_transactions(session, user.id)
        if text_matches(field, operator, pattern, item)
    ]
    return RulePreview(
        match_count=len(matches),
        examples=[item.description for item in matches[:PREVIEW_EXAMPLES]],
    )


@router.post("/category-rules", response_model=RuleSaved, status_code=status.HTTP_201_CREATED)
def create_rule(payload: RuleCreate, user: CurrentUser, session: DbSession) -> RuleSaved:
    """Add a rule after the existing ones and, by default, apply it to past transactions."""
    get_owned_category(session, user.id, payload.category_id)
    last_priority = session.scalar(
        select(func.max(CategoryRule.priority)).where(CategoryRule.user_id == user.id)
    )
    rule = CategoryRule(
        user_id=user.id,
        priority=(last_priority or 0) + 1,
        **payload.model_dump(exclude={"apply_to_existing"}),
    )
    session.add(rule)
    session.commit()
    changed = recategorize(session, user.id) if payload.apply_to_existing else 0
    return _saved(session, rule, changed)


@router.patch("/category-rules/{rule_id}", response_model=RuleSaved)
def update_rule(
    rule_id: int,
    payload: RuleUpdate,
    user: CurrentUser,
    session: DbSession,
) -> RuleSaved:
    """Change a rule and re-run the automation so past transactions follow it."""
    rule = _get_owned_rule(session, user.id, rule_id)
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if "category_id" in changes:
        get_owned_category(session, user.id, changes["category_id"])
    for field, value in changes.items():
        setattr(rule, field, value)
    session.commit()
    return _saved(session, rule, recategorize(session, user.id))


@router.delete("/category-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: int, user: CurrentUser, session: DbSession) -> None:
    """Delete a rule; transactions it categorized fall back to the mappings."""
    session.delete(_get_owned_rule(session, user.id, rule_id))
    session.commit()
    recategorize(session, user.id)


@router.put("/category-rules/order", response_model=list[RuleOut])
def reorder_rules(payload: RuleOrder, user: CurrentUser, session: DbSession) -> list[RuleOut]:
    """Set the evaluation order; ``rule_ids`` must list every rule of the user once."""
    rules = {
        rule.id: rule
        for rule in session.scalars(select(CategoryRule).where(CategoryRule.user_id == user.id))
    }
    if sorted(payload.rule_ids) != sorted(rules):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "A nova ordem precisa conter todas as regras, uma vez cada.",
        )
    for position, rule_id in enumerate(payload.rule_ids, start=1):
        rules[rule_id].priority = position
    session.commit()
    recategorize(session, user.id)
    return list_rules(user, session)


@router.get("/category-mappings", response_model=list[MappingOut])
def list_mappings(user: CurrentUser, session: DbSession) -> list[MappingOut]:
    """Pluggy categories found in the user's transactions and their Lumen category."""
    rows = session.execute(
        select(Transaction.pluggy_category_id, Transaction.pluggy_category, func.count())
        .where(Transaction.user_id == user.id, Transaction.pluggy_category_id.is_not(None))
        .group_by(Transaction.pluggy_category_id, Transaction.pluggy_category)
        .order_by(func.count().desc())
    ).all()
    tree = {node.id: node for node in session.scalars(select(PluggyCategory))}
    custom = set(
        session.scalars(
            select(CategoryMapping.pluggy_category_id).where(CategoryMapping.user_id == user.id)
        )
    )
    categories = {
        category.id: category
        for category in session.scalars(select(Category).where(Category.user_id == user.id))
    }
    categorizer = Categorizer(session, user.id)
    mappings = []
    for pluggy_id, pluggy_name, count in rows:
        if pluggy_id is None:
            continue
        category_id, _ = categorizer.resolve_pluggy_category(pluggy_id, pluggy_name)
        node = tree.get(pluggy_id)
        parent = tree.get(node.parent_id) if node and node.parent_id else None
        mappings.append(
            MappingOut(
                pluggy_category_id=pluggy_id,
                name=_display_name(node, pluggy_name or pluggy_id),
                parent_name=_display_name(parent, None) if parent else None,
                transaction_count=count,
                category=(
                    CategoryOut.model_validate(categories[category_id])
                    if category_id in categories
                    else None
                ),
                is_custom=pluggy_id in custom,
            )
        )
    return mappings


@router.put("/category-mappings/{pluggy_category_id}", response_model=Recategorized)
def set_mapping(
    pluggy_category_id: str,
    payload: MappingUpdate,
    user: CurrentUser,
    session: DbSession,
) -> Recategorized:
    """Send a Pluggy category to a Lumen category and recategorize."""
    if payload.category_id is not None:
        get_owned_category(session, user.id, payload.category_id)
    mapping = session.scalar(
        select(CategoryMapping).where(
            CategoryMapping.user_id == user.id,
            CategoryMapping.pluggy_category_id == pluggy_category_id,
        )
    )
    if mapping is None:
        mapping = CategoryMapping(user_id=user.id, pluggy_category_id=pluggy_category_id)
        session.add(mapping)
    mapping.category_id = payload.category_id
    session.commit()
    return Recategorized(recategorized=recategorize(session, user.id))


@router.delete("/category-mappings/{pluggy_category_id}", response_model=Recategorized)
def reset_mapping(pluggy_category_id: str, user: CurrentUser, session: DbSession) -> Recategorized:
    """Drop the user's choice for a Pluggy category, back to the default mapping."""
    mapping = session.scalar(
        select(CategoryMapping).where(
            CategoryMapping.user_id == user.id,
            CategoryMapping.pluggy_category_id == pluggy_category_id,
        )
    )
    if mapping is not None:
        session.delete(mapping)
        session.commit()
    return Recategorized(recategorized=recategorize(session, user.id))


@router.post("/transactions/recategorize", response_model=Recategorized)
def recategorize_all(user: CurrentUser, session: DbSession) -> Recategorized:
    """Re-run rules and mappings on every transaction the user didn't categorize by hand."""
    return Recategorized(recategorized=recategorize(session, user.id))


def _user_transactions(session: DbSession, user_id: int) -> list[Transaction]:
    return list(session.scalars(select(Transaction).where(Transaction.user_id == user_id)))


def _get_owned_rule(session: DbSession, user_id: int, rule_id: int) -> CategoryRule:
    rule = session.scalar(
        select(CategoryRule).where(CategoryRule.id == rule_id, CategoryRule.user_id == user_id)
    )
    if rule is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Regra não encontrada.")
    return rule


def _saved(session: DbSession, rule: CategoryRule, changed: int) -> RuleSaved:
    session.refresh(rule)
    matches = sum(rule_matches(rule, item) for item in _user_transactions(session, rule.user_id))
    out = RuleOut.model_validate(rule).model_copy(update={"match_count": matches})
    return RuleSaved(rule=out, recategorized=changed)


def _display_name(node: PluggyCategory | None, fallback: str | None) -> str:
    if node is None:
        return fallback or ""
    return node.description_translated or node.description
