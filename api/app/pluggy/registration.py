"""Registers Lumen's webhook URL on the Pluggy application (run once per deploy)."""

from urllib.parse import urlsplit

from app.pluggy.client import PluggyClient
from app.pluggy.schemas import PluggyWebhookData
from app.pluggy.webhook_auth import SECRET_HEADER

WEBHOOK_PATH = "/api/webhooks/pluggy"
# One subscription for every event; the worker ignores the ones Lumen doesn't use.
WEBHOOK_EVENT = "all"


def webhook_url(public_url: str) -> str:
    """The webhook endpoint for a public base URL such as ``https://lumen.example.com``.

    Raises:
        ValueError: If the URL is not HTTPS (Pluggy only delivers to public HTTPS URLs).
    """
    parts = urlsplit(public_url.strip())
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError(f"expected a public https:// URL, got {public_url!r}")
    return f"https://{parts.netloc}{WEBHOOK_PATH}"


def register_webhook(
    client: PluggyClient, *, url: str, header_secret: str
) -> tuple[PluggyWebhookData, bool]:
    """Create the webhook, or update the existing one for ``url``; returns it and if it's new.

    Updating instead of creating keeps a single subscription when the command runs again,
    and also rotates the secret header and re-enables a webhook Pluggy disabled.
    """
    headers = {SECRET_HEADER: header_secret} if header_secret else {}
    existing = next(
        (
            webhook
            for webhook in client.list_webhooks()
            if webhook.url == url and webhook.event == WEBHOOK_EVENT
        ),
        None,
    )
    if existing:
        return client.update_webhook(existing.id, url=url, headers=headers), False
    return client.create_webhook(event=WEBHOOK_EVENT, url=url, headers=headers), True
