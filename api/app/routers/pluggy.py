from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.deps import CurrentUser, DbSession
from app.models import PluggyItem
from app.pluggy.client import PluggyClient, PluggyError, PluggyNotConfiguredError, get_pluggy_client
from app.pluggy.sync import ItemOwnedByAnotherUserError, register_item, sync_item
from app.schemas.pluggy import (
    ConnectTokenOut,
    ConnectTokenRequest,
    ItemOut,
    RegisterItemRequest,
    SyncOut,
)

router = APIRouter(prefix="/api/pluggy", tags=["pluggy"])


def pluggy_client() -> PluggyClient:
    """FastAPI dependency: the configured Pluggy client, or 503 if it isn't configured."""
    try:
        return get_pluggy_client()
    except PluggyNotConfiguredError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Integração com a Pluggy não configurada no servidor.",
        ) from error


Pluggy = Annotated[PluggyClient, Depends(pluggy_client)]


@router.post("/connect-token", response_model=ConnectTokenOut)
def create_connect_token(
    payload: ConnectTokenRequest,
    user: CurrentUser,
    session: DbSession,
    client: Pluggy,
) -> ConnectTokenOut:
    """Token for the Connect widget; with ``item_id`` it reconnects that (own) item."""
    pluggy_item_id = None
    if payload.item_id is not None:
        pluggy_item_id = _get_owned_item(session, user.id, payload.item_id).pluggy_item_id
    with _pluggy_errors():
        token = client.create_connect_token(client_user_id=str(user.id), item_id=pluggy_item_id)
    return ConnectTokenOut(
        access_token=token,
        include_sandbox=get_settings().pluggy_include_sandbox,
    )


@router.get("/items", response_model=list[ItemOut])
def list_items(user: CurrentUser, session: DbSession) -> list[PluggyItem]:
    """The user's bank connections with their accounts."""
    query = (
        select(PluggyItem)
        .where(PluggyItem.user_id == user.id)
        .options(selectinload(PluggyItem.accounts))
        .order_by(PluggyItem.connector_name)
    )
    return list(session.scalars(query))


@router.post("/items", response_model=SyncOut, status_code=status.HTTP_201_CREATED)
def add_item(
    payload: RegisterItemRequest,
    user: CurrentUser,
    session: DbSession,
    client: Pluggy,
) -> SyncOut:
    """Link a Pluggy item to the user and import its data."""
    with _pluggy_errors():
        try:
            item, result = register_item(session, client, user, payload.pluggy_item_id)
        except ItemOwnedByAnotherUserError as error:
            raise HTTPException(status.HTTP_409_CONFLICT, "Conexão já vinculada.") from error
    return SyncOut(
        item=ItemOut.model_validate(item),
        created=result.created,
        updated=result.updated,
        deleted=result.deleted,
    )


@router.post("/items/{item_id}/sync", response_model=SyncOut)
def sync(item_id: int, user: CurrentUser, session: DbSession, client: Pluggy) -> SyncOut:
    """Re-read the item's recent data from Pluggy.

    This does not ask the bank for new data (that would count against Open Finance's
    monthly limits); Pluggy refreshes items on its own schedule and Lumen reads them.
    """
    item = _get_owned_item(session, user.id, item_id)
    with _pluggy_errors():
        result = sync_item(session, client, item)
    return SyncOut(
        item=ItemOut.model_validate(item),
        created=result.created,
        updated=result.updated,
        deleted=result.deleted,
    )


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(item_id: int, user: CurrentUser, session: DbSession, client: Pluggy) -> None:
    """Revoke the connection at Pluggy and delete its accounts and transactions here."""
    item = _get_owned_item(session, user.id, item_id)
    with _pluggy_errors():
        client.delete_item(item.pluggy_item_id)
    session.delete(item)
    session.commit()


def _get_owned_item(session: DbSession, user_id: int, item_id: int) -> PluggyItem:
    item = session.scalar(
        select(PluggyItem).where(PluggyItem.id == item_id, PluggyItem.user_id == user_id)
    )
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conexão não encontrada.")
    return item


@contextmanager
def _pluggy_errors() -> Iterator[None]:
    """Translate Pluggy/network failures into user-facing HTTP errors."""
    try:
        yield
    except PluggyError as error:
        if error.status == 404:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND,
                "A Pluggy não encontrou essa conexão. Confira o ID.",
            ) from error
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "A Pluggy não respondeu como esperado. Tente de novo em instantes.",
        ) from error
    except httpx.HTTPError as error:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "Não foi possível falar com a Pluggy. Tente de novo em instantes.",
        ) from error
