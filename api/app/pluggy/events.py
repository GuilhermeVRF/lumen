"""Durable queue of Pluggy webhook events, stored by the API and processed by the worker."""

import datetime
import logging
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import PluggyItem, WebhookEvent, WebhookEventStatus
from app.pluggy.client import PluggyClient, PluggyError
from app.pluggy.sync import (
    apply_deleted,
    apply_updated,
    import_created,
    refresh_item_status,
    sync_item,
)

logger = logging.getLogger(__name__)

# Delay before each retry; after the last one the event stays FAILED for inspection.
RETRY_DELAYS = (
    datetime.timedelta(minutes=1),
    datetime.timedelta(minutes=5),
    datetime.timedelta(minutes=30),
    datetime.timedelta(hours=2),
    datetime.timedelta(hours=6),
)
MAX_ATTEMPTS = len(RETRY_DELAYS) + 1

_SYNC_EVENTS = frozenset({"item/created", "item/updated", "item/login_succeeded"})
_STATUS_EVENTS = frozenset({"item/error", "item/waiting_user_input", "item/waiting_user_action"})


def store_event(session: Session, payload: dict[str, Any]) -> bool:
    """Save a notification for later processing; returns ``False`` if it was a duplicate.

    Pluggy retries deliveries and may send one event to several URLs with the same
    ``eventId``, so the id is the de-duplication key.
    """
    statement = (
        insert(WebhookEvent)
        .values(event_id=str(payload["eventId"]), event=str(payload["event"]), payload=payload)
        .on_conflict_do_nothing(index_elements=[WebhookEvent.event_id])
        .returning(WebhookEvent.id)
    )
    inserted_id = session.scalar(statement)
    session.commit()
    return inserted_id is not None


def process_next_event(session: Session, client: PluggyClient) -> bool:
    """Process one due event, if any; returns whether there was one.

    ``FOR UPDATE SKIP LOCKED`` lets several workers drain the queue without picking the
    same event twice.
    """
    now = datetime.datetime.now(datetime.UTC)
    event = session.scalar(
        select(WebhookEvent)
        .where(
            WebhookEvent.status.in_([WebhookEventStatus.PENDING, WebhookEventStatus.FAILED]),
            WebhookEvent.attempts < MAX_ATTEMPTS,
            WebhookEvent.next_attempt_at <= now,
        )
        .order_by(WebhookEvent.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if event is None:
        session.rollback()
        return False

    try:
        _handle(session, client, event.event, event.payload)
    except (PluggyError, httpx.HTTPError, ValueError, KeyError) as error:
        session.rollback()
        _mark_failed(session, event.id, error)
        return True

    event.status = WebhookEventStatus.DONE
    event.attempts += 1
    event.processed_at = datetime.datetime.now(datetime.UTC)
    event.last_error = None
    session.commit()
    return True


def _handle(session: Session, client: PluggyClient, name: str, payload: dict[str, Any]) -> None:
    if name in _SYNC_EVENTS or name in _STATUS_EVENTS or name == "item/deleted":
        _handle_item_event(session, client, name, payload)
    elif name == "transactions/created":
        link = payload.get("createdTransactionsLinkV2") or payload["createdTransactionsLink"]
        import_created(session, client, link)
    elif name == "transactions/updated":
        apply_updated(session, client, payload["accountId"], payload["transactionIds"])
    elif name == "transactions/deleted":
        apply_deleted(session, payload["transactionIds"])
    else:
        logger.info("Ignoring Pluggy event %s", name)


def _handle_item_event(
    session: Session,
    client: PluggyClient,
    name: str,
    payload: dict[str, Any],
) -> None:
    item = session.scalar(select(PluggyItem).where(PluggyItem.pluggy_item_id == payload["itemId"]))
    if item is None:
        # Items are linked when the user registers them in Lumen; until then there is
        # no owner to import into, and the registration does a full import anyway.
        logger.info("Ignoring %s for unregistered item %s", name, payload["itemId"])
        return
    if name == "item/deleted":
        item.status = "DELETED"
        session.commit()
    elif name in _SYNC_EVENTS:
        sync_item(session, client, item)
    else:
        refresh_item_status(session, client, item)


def _mark_failed(session: Session, event_id: int, error: Exception) -> None:
    event = session.get(WebhookEvent, event_id)
    if event is None:
        return
    event.attempts += 1
    event.status = WebhookEventStatus.FAILED
    event.last_error = f"{type(error).__name__}: {error}"[:2000]
    delay = RETRY_DELAYS[min(event.attempts - 1, len(RETRY_DELAYS) - 1)]
    event.next_attempt_at = datetime.datetime.now(datetime.UTC) + delay
    session.commit()
    logger.warning(
        "Pluggy event %s (%s) failed on attempt %s: %s",
        event.event_id,
        event.event,
        event.attempts,
        event.last_error,
    )
