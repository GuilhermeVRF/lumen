import json
import logging

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool

from app.config import get_settings
from app.deps import DbSession
from app.pluggy.events import store_event
from app.pluggy.webhook_auth import (
    SECRET_HEADER,
    SIGNATURE_HEADER,
    is_shared_secret_valid,
    is_signature_valid,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


@router.post("/pluggy", status_code=status.HTTP_202_ACCEPTED)
async def receive_pluggy_webhook(request: Request, session: DbSession) -> Response:
    """Authenticate a Pluggy notification and queue it; the worker processes it later.

    Pluggy waits at most 10 seconds and retries on failure, so nothing slow happens here.
    401 is used for requests that are not from Pluggy (Pluggy never retries a 401) and
    503 when the server has no webhook secret configured (so the event is retried).
    """
    raw_body = await request.body()
    _authenticate(request, raw_body)

    try:
        payload = json.loads(raw_body)
        event_id, event = payload["eventId"], payload["event"]
    except (ValueError, KeyError, TypeError) as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid payload") from error

    expected_client = get_settings().pluggy_client_id
    if payload.get("clientId") and payload["clientId"] != expected_client:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown client")

    if not await run_in_threadpool(store_event, session, payload):
        logger.info("Duplicate Pluggy event %s (%s) ignored", event_id, event)
    return Response(status_code=status.HTTP_202_ACCEPTED)


def _authenticate(request: Request, raw_body: bytes) -> None:
    settings = get_settings()
    signing_secret = settings.pluggy_webhook_signing_secret
    header_secret = settings.pluggy_webhook_header_secret
    if not signing_secret and not header_secret:
        logger.error("Pluggy webhook received but no webhook secret is configured")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Webhook not configured")

    signed_ok = bool(signing_secret) and is_signature_valid(
        raw_body,
        request.headers.get(SIGNATURE_HEADER),
        signing_secret,
    )
    header_ok = bool(header_secret) and is_shared_secret_valid(
        request.headers.get(SECRET_HEADER),
        header_secret,
    )
    if not (signed_ok or header_ok):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid webhook credentials")
