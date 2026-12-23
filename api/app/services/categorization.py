"""Decide the category of each transaction: rules, then mappings of Pluggy categories."""

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Category,
    CategoryKind,
    CategoryMapping,
    CategoryRule,
    CategorySource,
    PluggyCategory,
    RuleField,
    RuleOperator,
    Transaction,
)

# Default Lumen category for Pluggy categories, by Pluggy's English description (the
# category tree in Pluggy's docs). Resolution walks from the transaction's category up
# to the root, so a specific entry ("Utilities") wins over its parent ("Housing").
# Third-party "Transfers" are deliberately absent: they can be anything.
DEFAULT_MAPPING_BY_PLUGGY_NAME = {
    "credit card payment": "Transferência",
    "same person transfer": "Transferência",
    "investments": "Transferência",
    "income": "Receitas",
    "groceries": "Alimentação",
    "food and drinks": "Alimentação",
    "housing": "Moradia",
    "rent": "Moradia",
    "utilities": "Contas da casa",
    "telecommunications": "Contas da casa",
    "transportation": "Transporte",
    "healthcare": "Saúde",
    "wellness and fitness": "Saúde",
    "education": "Educação",
    "digital services": "Assinaturas",
    "leisure": "Lazer",
    "travel": "Lazer",
    "tickets": "Lazer",
    "gambling": "Lazer",
    "services": "Outros",
    "shopping": "Outros",
    "donations": "Outros",
    "taxes": "Outros",
    "bank fees": "Outros",
    "insurance": "Outros",
    "legal obligations": "Outros",
    "loans and financing": "Outros",
}

# Operation types that always move money between the user's own products.
_TRANSFER_OPERATIONS = frozenset({"PAGAMENTO_FATURA"})
# Sources a recategorization must not overwrite.
_STICKY_SOURCES = frozenset({CategorySource.USER, CategorySource.TRANSFER})


@dataclass(frozen=True)
class Decision:
    """What the automation would set on a transaction."""

    category_id: int | None
    source: CategorySource | None
    is_transfer: bool


def normalize_text(text: str | None) -> str:
    """Case- and accent-insensitive form used by rules ("Pão de Açúcar" -> "pao de acucar")."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(without_accents.casefold().split())


def rule_matches(rule: CategoryRule, transaction: Transaction) -> bool:
    """Whether ``rule`` applies to ``transaction``."""
    return text_matches(rule.field, rule.operator, rule.pattern, transaction)


def text_matches(
    field: RuleField,
    operator: RuleOperator,
    pattern: str,
    transaction: Transaction,
) -> bool:
    """Evaluate one rule condition (shared by saved rules and previews)."""
    source = transaction.merchant_name if field == RuleField.MERCHANT else transaction.description
    text = normalize_text(source)
    wanted = normalize_text(pattern)
    if not wanted or not text:
        return False
    if operator == RuleOperator.EQUALS:
        return text == wanted
    if operator == RuleOperator.STARTS_WITH:
        return text.startswith(wanted)
    return wanted in text


class Categorizer:
    """Holds one user's rules, mappings and categories to categorize many transactions."""

    def __init__(self, session: Session, user_id: int):
        categories = list(session.scalars(select(Category).where(Category.user_id == user_id)))
        self._kinds = {category.id: category.kind for category in categories}
        self._by_name = {normalize_text(category.name): category.id for category in categories}
        self._rules = list(
            session.scalars(
                select(CategoryRule)
                .where(CategoryRule.user_id == user_id, CategoryRule.is_active.is_(True))
                .order_by(CategoryRule.priority, CategoryRule.id)
            )
        )
        self._mappings = {
            mapping.pluggy_category_id: mapping.category_id
            for mapping in session.scalars(
                select(CategoryMapping).where(CategoryMapping.user_id == user_id)
            )
        }
        self._tree = {
            node.id: (node.description, node.parent_id)
            for node in session.scalars(select(PluggyCategory))
        }

    @property
    def transfer_category_id(self) -> int | None:
        """The user's "Transferência" category, if it still exists."""
        return self._by_name.get(normalize_text("Transferência"))

    def apply(self, transaction: Transaction) -> bool:
        """Set the automatic category/transfer flag, unless the user decided them.

        Returns:
            Whether anything changed.
        """
        if transaction.category_source in _STICKY_SOURCES:
            return False
        decision = self.decide(transaction)
        before = (transaction.category_id, transaction.category_source, transaction.is_transfer)
        transaction.category_id = decision.category_id
        transaction.category_source = decision.source
        if not transaction.transfer_locked:
            transaction.is_transfer = decision.is_transfer
        return before != (
            transaction.category_id,
            transaction.category_source,
            transaction.is_transfer,
        )

    def decide(self, transaction: Transaction) -> Decision:
        """The category the automation picks: first matching rule, then mappings."""
        for rule in self._rules:
            if rule_matches(rule, transaction):
                return self._decision(rule.category_id, CategorySource.RULE, transaction, rule)
        category_id, mapped = self._mapped_category(transaction)
        if mapped:
            return self._decision(category_id, CategorySource.MAPPING, transaction)
        return self._decision(None, None, transaction)

    def _decision(
        self,
        category_id: int | None,
        source: CategorySource | None,
        transaction: Transaction,
        rule: CategoryRule | None = None,
    ) -> Decision:
        is_transfer = (
            transaction.operation_type in _TRANSFER_OPERATIONS
            or (rule is not None and rule.mark_as_transfer)
            or (category_id is not None and self._kinds.get(category_id) == CategoryKind.TRANSFER)
        )
        return Decision(category_id=category_id, source=source, is_transfer=is_transfer)

    def resolve_pluggy_category(
        self,
        pluggy_category_id: str | None,
        name: str | None,
    ) -> tuple[int | None, bool]:
        """Lumen category for a Pluggy category; returns (category, whether a mapping applied)."""
        for pluggy_id, lineage_name in self._lineage(pluggy_category_id, name):
            if pluggy_id is not None and pluggy_id in self._mappings:
                return self._mappings[pluggy_id], True
            default_name = DEFAULT_MAPPING_BY_PLUGGY_NAME.get(normalize_text(lineage_name))
            if default_name is not None:
                category_id = self._by_name.get(normalize_text(default_name))
                return category_id, category_id is not None
        return None, False

    def _mapped_category(self, transaction: Transaction) -> tuple[int | None, bool]:
        """Walk the Pluggy category and its ancestors; returns (category, found)."""
        return self.resolve_pluggy_category(
            transaction.pluggy_category_id,
            transaction.pluggy_category,
        )

    def _lineage(
        self,
        pluggy_category_id: str | None,
        name: str | None,
    ) -> Iterable[tuple[str | None, str | None]]:
        """(id, English name) from a Pluggy category up to the root.

        Without the tree (not fetched yet), only the name carried by the transaction is known.
        """
        current = pluggy_category_id
        if current not in self._tree:
            yield current, name
            return
        visited: set[str] = set()
        while current is not None and current in self._tree and current not in visited:
            visited.add(current)
            node_name, parent = self._tree[current]
            yield current, node_name
            current = parent


def recategorize(session: Session, user_id: int) -> int:
    """Re-run the automation on every transaction the user didn't categorize; returns changes."""
    categorizer = Categorizer(session, user_id)
    changed = sum(
        categorizer.apply(transaction)
        for transaction in session.scalars(
            select(Transaction).where(Transaction.user_id == user_id)
        )
    )
    session.commit()
    return changed
