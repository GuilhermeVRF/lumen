"""CSV export of transactions, shaped for spreadsheets set to Brazilian Portuguese."""

import csv
import io
from collections.abc import Iterable, Iterator
from decimal import Decimal

from app.models import Direction, Transaction, TransactionStatus

HEADER = (
    "Data",
    "Descrição",
    "Estabelecimento",
    "Categoria",
    "Conta",
    "Tipo",
    "Valor",
    "Fora dos totais",
    "Status",
    "Observação",
)
# Excel and LibreOffice treat cells starting with these as formulas; bank descriptions
# are third-party text, so they are neutralized (CSV/formula injection).
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def transactions_csv(transactions: Iterable[Transaction]) -> Iterator[str]:
    """Yield the CSV text in chunks: UTF-8 BOM, ``;`` separator, comma decimals."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    yield "﻿"
    writer.writerow(HEADER)
    for transaction in transactions:
        writer.writerow(_row(transaction))
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate()
    yield buffer.getvalue()


def _row(transaction: Transaction) -> list[str]:
    signed = transaction.amount if transaction.direction == Direction.IN else -transaction.amount
    return [
        transaction.date.strftime("%d/%m/%Y"),
        _safe(transaction.description),
        _safe(transaction.merchant_name),
        _safe(transaction.category.name if transaction.category else "Sem categoria"),
        _safe(transaction.account.name if transaction.account else "Manual"),
        "Entrada" if transaction.direction == Direction.IN else "Saída",
        _decimal(signed),
        "Sim" if transaction.is_transfer else "Não",
        "Pendente" if transaction.status == TransactionStatus.PENDING else "Efetivada",
        _safe(transaction.notes),
    ]


def _decimal(value: Decimal) -> str:
    return f"{value:.2f}".replace(".", ",")


def _safe(text: str | None) -> str:
    if not text:
        return ""
    return f"'{text}" if text.startswith(_FORMULA_PREFIXES) else text
