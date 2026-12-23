from datetime import date
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.models import (
    Category,
    CategoryMapping,
    CategoryRule,
    CategorySource,
    PluggyCategory,
    RuleField,
    RuleOperator,
    Transaction,
    TransactionSource,
    User,
)
from app.services.categorization import Categorizer, normalize_text, recategorize, text_matches
from tests.factories import add_transaction, category_named
from tests.fake_pluggy import CATEGORY_TREE

DAY = date(2026, 12, 5)


def _imported(session: Session, user: User, **kwargs: Any) -> Transaction:
    return add_transaction(
        session,
        user,
        on=DAY,
        amount="10",
        source=TransactionSource.PLUGGY,
        **kwargs,
    )


def _seed_tree(session: Session) -> None:
    session.add_all(
        PluggyCategory(
            id=node["id"],
            description=node["description"],
            description_translated=node.get("descriptionTranslated"),
            parent_id=node.get("parentId"),
        )
        for node in CATEGORY_TREE
    )
    session.flush()


def _rule(
    session: Session,
    user: User,
    pattern: str,
    category: str,
    *,
    priority: int = 1,
    operator: RuleOperator = RuleOperator.CONTAINS,
    field: RuleField = RuleField.DESCRIPTION,
    mark_as_transfer: bool = False,
) -> CategoryRule:
    rule = CategoryRule(
        user_id=user.id,
        field=field,
        operator=operator,
        pattern=pattern,
        category_id=category_named(session, user, category).id,
        priority=priority,
        mark_as_transfer=mark_as_transfer,
    )
    session.add(rule)
    session.flush()
    return rule


def _category_name(session: Session, transaction: Transaction) -> str | None:
    """Read by id: the ``category`` relationship stays cached when only the id changes."""
    if transaction.category_id is None:
        return None
    category = session.get(Category, transaction.category_id)
    return category.name if category else None


def test_should_normalize_case_accents_and_spaces() -> None:
    assert normalize_text("  Pão  de AÇÚCAR ") == "pao de acucar"


@pytest.mark.parametrize(
    ("operator", "pattern", "expected"),
    [
        (RuleOperator.CONTAINS, "acucar", True),
        (RuleOperator.STARTS_WITH, "pao de", True),
        (RuleOperator.STARTS_WITH, "acucar", False),
        (RuleOperator.EQUALS, "PÃO DE AÇÚCAR 0231", True),
        (RuleOperator.EQUALS, "pao de acucar", False),
    ],
)
def test_should_evaluate_rule_operators(
    session: Session,
    user: User,
    operator: RuleOperator,
    pattern: str,
    expected: bool,
) -> None:
    transaction = _imported(session, user, description="Pão de Açúcar 0231")

    assert text_matches(RuleField.DESCRIPTION, operator, pattern, transaction) is expected


def test_should_match_merchant_field(session: Session, user: User) -> None:
    transaction = _imported(session, user, description="IFD*XPTO", merchant="iFood")

    assert text_matches(RuleField.MERCHANT, RuleOperator.EQUALS, "ifood", transaction)
    assert not text_matches(RuleField.DESCRIPTION, RuleOperator.CONTAINS, "ifood", transaction)


def test_should_let_rules_win_over_mappings_in_priority_order(
    session: Session,
    user: User,
) -> None:
    _rule(session, user, "uber", "Lazer", priority=2)
    _rule(session, user, "uber", "Transporte", priority=1)
    transaction = _imported(
        session,
        user,
        description="UBER *TRIP",
        pluggy_category=("07000000", "Groceries"),
    )

    Categorizer(session, user.id).apply(transaction)

    assert _category_name(session, transaction) == "Transporte"
    assert transaction.category_source == CategorySource.RULE


def test_should_map_by_pluggy_name_without_the_tree(session: Session, user: User) -> None:
    transaction = _imported(session, user, pluggy_category=("07010000", "Groceries"))

    Categorizer(session, user.id).apply(transaction)

    assert _category_name(session, transaction) == "Alimentação"
    assert transaction.category_source == CategorySource.MAPPING


def test_should_prefer_most_specific_pluggy_category(session: Session, user: User) -> None:
    _seed_tree(session)
    utilities = _imported(session, user, pluggy_category=("17030000", "Utilities"))
    housing = _imported(session, user, pluggy_category=("17000000", "Housing"))

    categorizer = Categorizer(session, user.id)
    categorizer.apply(utilities)
    categorizer.apply(housing)

    assert _category_name(session, utilities) == "Contas da casa"
    assert _category_name(session, housing) == "Moradia"


def test_should_apply_user_mapping_of_a_parent_to_its_children(
    session: Session,
    user: User,
) -> None:
    _seed_tree(session)
    session.add(
        CategoryMapping(
            user_id=user.id,
            pluggy_category_id="19000000",
            category_id=category_named(session, user, "Lazer").id,
        )
    )
    session.flush()
    taxi = _imported(session, user, pluggy_category=("19050000", "Taxi and ride-hailing"))

    Categorizer(session, user.id).apply(taxi)

    assert _category_name(session, taxi) == "Lazer"


def test_should_leave_uncategorized_when_mapped_to_none(session: Session, user: User) -> None:
    session.add(CategoryMapping(user_id=user.id, pluggy_category_id="07010000", category_id=None))
    session.flush()
    transaction = _imported(session, user, pluggy_category=("07010000", "Groceries"))

    Categorizer(session, user.id).apply(transaction)

    assert transaction.category_id is None


def test_should_mark_transfer_categories_out_of_totals(session: Session, user: User) -> None:
    _seed_tree(session)
    card_bill = _imported(session, user, pluggy_category=("05100000", "Credit card payment"))
    third_party = _imported(session, user, pluggy_category=("05000000", "Transfers"))

    categorizer = Categorizer(session, user.id)
    categorizer.apply(card_bill)
    categorizer.apply(third_party)

    assert (_category_name(session, card_bill), card_bill.is_transfer) == ("Transferência", True)
    assert (third_party.category_id, third_party.is_transfer) == (None, False)


def test_should_mark_transfer_when_rule_says_so(session: Session, user: User) -> None:
    _rule(session, user, "aplicacao", "Outros", mark_as_transfer=True)
    transaction = _imported(session, user, description="APLICAÇÃO CDB")

    Categorizer(session, user.id).apply(transaction)

    assert transaction.is_transfer is True


def test_should_never_override_user_choices(session: Session, user: User) -> None:
    _rule(session, user, "uber", "Transporte")
    chosen = _imported(
        session,
        user,
        description="UBER",
        category=category_named(session, user, "Lazer"),
    )
    chosen.category_source = CategorySource.USER
    locked = _imported(session, user, description="UBER", is_transfer=True)
    locked.transfer_locked = True

    changed = recategorize(session, user.id)

    assert _category_name(session, chosen) == "Lazer"
    assert locked.is_transfer is True
    assert _category_name(session, locked) == "Transporte"
    assert changed == 1
