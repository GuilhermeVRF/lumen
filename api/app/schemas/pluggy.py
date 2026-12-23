import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.models import AccountType

PluggyId = Annotated[str, Field(pattern=r"^[0-9a-fA-F-]{8,64}$")]


class ConnectTokenRequest(BaseModel):
    """Ask for a widget token; pass ``item_id`` (Lumen id) to reconnect an existing item."""

    item_id: int | None = None


class ConnectTokenOut(BaseModel):
    """Token for the Pluggy Connect widget plus how to configure it."""

    access_token: str
    include_sandbox: bool


class RegisterItemRequest(BaseModel):
    """Link a Pluggy item: from the widget's ``onSuccess`` or pasted from Meu Pluggy."""

    pluggy_item_id: PluggyId


class AccountOut(BaseModel):
    """An account as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    type: AccountType
    subtype: str | None
    name: str
    number: str | None
    currency: str
    balance: Decimal
    credit_limit: Decimal | None
    available_credit_limit: Decimal | None
    balance_due_date: datetime.date | None


class ItemOut(BaseModel):
    """A bank connection with its accounts."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    pluggy_item_id: str
    connector_name: str
    connector_image_url: str | None
    connector_color: str | None
    status: str
    execution_status: str | None
    error_code: str | None
    error_message: str | None
    consent_expires_at: datetime.datetime | None
    pluggy_updated_at: datetime.datetime | None
    last_synced_at: datetime.datetime | None
    accounts: list[AccountOut]


class SyncOut(BaseModel):
    """Result of a manual sync."""

    item: ItemOut
    created: int
    updated: int
    deleted: int
