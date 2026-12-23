import datetime
import hashlib
import hmac
import json
import time
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import PluggyItem, Transaction, User, WebhookEvent, WebhookEventStatus
from app.pluggy.client import PluggyClient
from app.pluggy.events import process_next_event
from app.pluggy.sync import register_item
from tests.fake_pluggy import BANK_ACCOUNT_ID, ITEM_ID, FakePluggy, item_payload

SIGNING_SECRET = "whsec_" + "ab" * 32


def _event(event: str = "transactions/deleted", **fields: Any) -> dict[str, Any]:
    return {
        "event": event,
        "eventId": fields.pop("eventId", "evt-1"),
        "clientId": "client-id",
        "itemId": ITEM_ID,
        "accountId": BANK_ACCOUNT_ID,
        "transactionIds": ["tx-salary"],
        **fields,
    }


def _post(client: TestClient, body: bytes, headers: dict[str, str]) -> int:
    # Webhooks come from Pluggy's servers: no session cookie, no CSRF header.
    response = client.post(
        "/api/webhooks/pluggy",
        content=body,
        headers={"Content-Type": "application/json", "X-Requested-With": "", **headers},
    )
    status_code: int = response.status_code
    return status_code


def _signature(body: bytes, timestamp: int, secret: str = SIGNING_SECRET) -> str:
    digest = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256)
    return f"t={timestamp},v1={digest.hexdigest()}"


def _stored(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(WebhookEvent)) or 0


def test_should_queue_event_with_shared_secret_header(client: TestClient, session: Session) -> None:
    status = _post(
        client, json.dumps(_event()).encode(), {"X-Lumen-Webhook-Secret": "header-secret"}
    )

    assert status == 202
    assert _stored(session) == 1


def test_should_store_duplicate_event_once(client: TestClient, session: Session) -> None:
    body = json.dumps(_event()).encode()
    headers = {"X-Lumen-Webhook-Secret": "header-secret"}

    statuses = [_post(client, body, headers), _post(client, body, headers)]

    assert statuses == [202, 202]
    assert _stored(session) == 1


@pytest.mark.parametrize(
    "headers",
    [{}, {"X-Lumen-Webhook-Secret": "wrong"}, {"X-Lumen-Webhook-Secret": ""}],
    ids=["missing", "wrong", "empty"],
)
def test_should_reject_without_valid_shared_secret(
    client: TestClient,
    session: Session,
    headers: dict[str, str],
) -> None:
    assert _post(client, json.dumps(_event()).encode(), headers) == 401
    assert _stored(session) == 0


def test_should_accept_valid_signature(client: TestClient, session: Session) -> None:
    get_settings().pluggy_webhook_header_secret = ""
    get_settings().pluggy_webhook_signing_secret = SIGNING_SECRET
    body = json.dumps(_event()).encode()

    status = _post(client, body, {"X-Pluggy-Signature": _signature(body, int(time.time()))})

    assert status == 202


@pytest.mark.parametrize(
    ("tamper", "age_seconds"),
    [(True, 0), (False, 6 * 60)],
    ids=["altered body", "replayed after 6 minutes"],
)
def test_should_reject_bad_signature(
    client: TestClient,
    session: Session,
    tamper: bool,
    age_seconds: int,
) -> None:
    get_settings().pluggy_webhook_header_secret = ""
    get_settings().pluggy_webhook_signing_secret = SIGNING_SECRET
    body = json.dumps(_event()).encode()
    signature = _signature(body, int(time.time()) - age_seconds)
    sent = body.replace(b"tx-salary", b"tx-rent") if tamper else body

    assert _post(client, sent, {"X-Pluggy-Signature": signature}) == 401
    assert _stored(session) == 0


def test_should_reject_events_of_another_application(client: TestClient, session: Session) -> None:
    body = json.dumps(_event(clientId="someone-else")).encode()

    assert _post(client, body, {"X-Lumen-Webhook-Secret": "header-secret"}) == 401


def test_should_answer_503_when_no_secret_is_configured(client: TestClient) -> None:
    get_settings().pluggy_webhook_header_secret = ""

    assert _post(client, json.dumps(_event()).encode(), {}) == 503


def _queue(session: Session, payload: dict[str, Any]) -> WebhookEvent:
    event = WebhookEvent(event_id=payload["eventId"], event=payload["event"], payload=payload)
    session.add(event)
    session.commit()
    return event


def test_should_process_queued_transaction_deletion(
    session: Session,
    pluggy: PluggyClient,
    user: User,
) -> None:
    register_item(session, pluggy, user, ITEM_ID)
    event = _queue(session, _event())

    assert process_next_event(session, pluggy) is True

    assert event.status == WebhookEventStatus.DONE
    assert (
        session.scalar(select(Transaction).where(Transaction.pluggy_transaction_id == "tx-salary"))
        is None
    )
    assert process_next_event(session, pluggy) is False


def test_should_back_off_after_a_failure(
    session: Session,
    pluggy: PluggyClient,
    fake_pluggy: FakePluggy,
    user: User,
) -> None:
    register_item(session, pluggy, user, ITEM_ID)
    event = _queue(session, _event("item/updated", eventId="evt-2"))
    fake_pluggy.fail_status = 500

    process_next_event(session, pluggy)

    session.refresh(event)
    assert event.status == WebhookEventStatus.FAILED
    assert event.attempts == 1
    assert event.next_attempt_at > datetime.datetime.now(datetime.UTC)
    assert process_next_event(session, pluggy) is False


def test_should_record_item_error_status(
    session: Session,
    pluggy: PluggyClient,
    fake_pluggy: FakePluggy,
    user: User,
) -> None:
    item, _ = register_item(session, pluggy, user, ITEM_ID)
    fake_pluggy.items[ITEM_ID] = item_payload(status="LOGIN_ERROR")
    _queue(session, _event("item/error", eventId="evt-3"))

    process_next_event(session, pluggy)

    session.refresh(item)
    assert item.status == "LOGIN_ERROR"


def test_should_ignore_events_of_unregistered_items(session: Session, pluggy: PluggyClient) -> None:
    event = _queue(session, _event("item/updated", eventId="evt-4"))

    process_next_event(session, pluggy)

    assert event.status == WebhookEventStatus.DONE
    assert session.scalar(select(func.count()).select_from(PluggyItem)) == 0
