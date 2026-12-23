"""Typed views of the Pluggy API responses Lumen reads (unknown fields are ignored)."""

import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class _PluggyModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="ignore")


class PluggyConnector(_PluggyModel):
    """The institution an item is connected to."""

    id: int
    name: str
    image_url: str | None = None
    primary_color: str | None = None


class PluggyCategoryData(_PluggyModel):
    """One node of ``GET /categories`` (Pluggy's category tree)."""

    id: str
    description: str
    description_translated: str | None = None
    parent_id: str | None = None


class PluggyWebhookData(_PluggyModel):
    """A webhook registered on the Pluggy application."""

    id: str
    event: str
    url: str
    disabled_at: datetime.datetime | None = None


class PluggyItemError(_PluggyModel):
    """Why the last execution of an item failed."""

    code: str | None = None
    message: str | None = None


class PluggyItemData(_PluggyModel):
    """``GET /items/{id}``."""

    id: str
    connector: PluggyConnector
    status: str
    execution_status: str | None = None
    error: PluggyItemError | None = None
    consent_expires_at: datetime.datetime | None = None
    last_updated_at: datetime.datetime | None = None


class PluggyCreditData(_PluggyModel):
    """Credit card details of a ``CREDIT`` account."""

    credit_limit: Decimal | None = None
    available_credit_limit: Decimal | None = None
    balance_close_date: datetime.date | None = None
    balance_due_date: datetime.date | None = None


class PluggyAccountData(_PluggyModel):
    """One entry of ``GET /accounts?itemId=``."""

    id: str
    type: str
    subtype: str | None = None
    name: str
    marketing_name: str | None = None
    number: str | None = None
    balance: Decimal
    currency_code: str = "BRL"
    credit_data: PluggyCreditData | None = None


class PluggyMerchant(_PluggyModel):
    """Merchant enrichment (only on plans that include it)."""

    name: str | None = None
    business_name: str | None = None


class PluggyTransactionData(_PluggyModel):
    """One entry of ``GET /v2/transactions``."""

    id: str
    account_id: str
    description: str
    amount: Decimal
    date: datetime.datetime
    type: str
    status: str
    currency_code: str = "BRL"
    category: str | None = None
    category_id: str | None = None
    merchant: PluggyMerchant | None = None
    operation_type: str | None = None
