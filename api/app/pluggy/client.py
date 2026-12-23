import logging
import threading
import time
from collections.abc import Iterator, Sequence
from datetime import date, datetime
from functools import lru_cache
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.config import get_settings
from app.pluggy.schemas import (
    PluggyAccountData,
    PluggyCategoryData,
    PluggyItemData,
    PluggyTransactionData,
    PluggyWebhookData,
)

logger = logging.getLogger(__name__)

# API keys live 2 hours; renew a little earlier so a key never expires mid-sync.
API_KEY_TTL_SECONDS = 110 * 60
MAX_IDS_PER_REQUEST = 500
_TRANSACTIONS_PATHS = frozenset({"/v2/transactions", "/transactions"})


class PluggyNotConfiguredError(Exception):
    """Raised when the Pluggy client id/secret are missing from the settings."""


class PluggyError(Exception):
    """A non-success answer from the Pluggy API."""

    def __init__(self, status: int, code: str | None, message: str, request_id: str | None):
        super().__init__(f"Pluggy {status} {code or ''}: {message} (request {request_id})")
        self.status = status
        self.code = code
        self.request_id = request_id


class PluggyClient:
    """Thin, typed wrapper around the parts of the Pluggy API that Lumen uses.

    The API key is kept only in memory and renewed before it expires (or right after
    a 401), never persisted.
    """

    def __init__(
        self,
        *,
        base_url: str,
        client_id: str,
        client_secret: str,
        http: httpx.Client | None = None,
    ):
        self._base_url = base_url.rstrip("/")
        self._client_id = client_id
        self._client_secret = client_secret
        self._http = http or httpx.Client(base_url=self._base_url, timeout=30.0)
        self._api_key: str | None = None
        self._api_key_expires_at = 0.0
        self._lock = threading.Lock()

    def create_connect_token(self, *, client_user_id: str, item_id: str | None = None) -> str:
        """Issue a 30-minute token for the Connect widget (scoped to ``item_id`` if given)."""
        body: dict[str, Any] = {"options": {"clientUserId": client_user_id}}
        if item_id:
            body["itemId"] = item_id
        response = self._request("POST", "/connect_token", json=body)
        return str(response.json()["accessToken"])

    def get_item(self, item_id: str) -> PluggyItemData:
        """Fetch an item's status and connector."""
        return PluggyItemData.model_validate(self._request("GET", f"/items/{item_id}").json())

    def delete_item(self, item_id: str) -> None:
        """Delete an item at Pluggy (revokes the connection); a missing item is fine."""
        try:
            self._request("DELETE", f"/items/{item_id}")
        except PluggyError as error:
            if error.status != 404:
                raise

    def list_accounts(self, item_id: str) -> list[PluggyAccountData]:
        """Every account (checking, savings, credit card) of an item."""
        payload = self._request("GET", "/accounts", params={"itemId": item_id}).json()
        return [PluggyAccountData.model_validate(entry) for entry in payload["results"]]

    def list_categories(self) -> list[PluggyCategoryData]:
        """Pluggy's whole category tree (paged by ``page``/``totalPages``)."""
        categories: list[PluggyCategoryData] = []
        page, total_pages = 1, 1
        while page <= total_pages:
            payload = self._request(
                "GET",
                "/categories",
                params={"page": str(page), "pageSize": "500"},
            ).json()
            categories += [PluggyCategoryData.model_validate(entry) for entry in payload["results"]]
            total_pages = int(payload.get("totalPages", 1))
            page += 1
        return categories

    def list_webhooks(self) -> list[PluggyWebhookData]:
        """Webhooks registered on the application."""
        payload = self._request("GET", "/webhooks").json()
        return [PluggyWebhookData.model_validate(entry) for entry in payload["results"]]

    def create_webhook(self, *, event: str, url: str, headers: dict[str, str]) -> PluggyWebhookData:
        """Subscribe ``url`` to ``event`` (``all`` for every event); ``headers`` go on each call."""
        body = {"event": event, "url": url, "headers": headers}
        return PluggyWebhookData.model_validate(
            self._request("POST", "/webhooks", json=body).json()
        )

    def update_webhook(
        self, webhook_id: str, *, url: str, headers: dict[str, str]
    ) -> PluggyWebhookData:
        """Point an existing webhook at ``url`` with ``headers`` (re-enables a disabled one)."""
        body = {"url": url, "headers": headers}
        response = self._request("PATCH", f"/webhooks/{webhook_id}", json=body)
        return PluggyWebhookData.model_validate(response.json())

    def iter_transactions(
        self,
        account_id: str,
        *,
        date_from: date | None = None,
        created_at_from: datetime | None = None,
    ) -> Iterator[PluggyTransactionData]:
        """Page through an account's transactions, optionally filtered by date or creation."""
        params: dict[str, str] = {"accountId": account_id}
        if date_from is not None:
            params["dateFrom"] = date_from.isoformat()
        if created_at_from is not None:
            params["createdAtFrom"] = created_at_from.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        yield from self._paginate("/v2/transactions", params)

    def iter_transactions_by_ids(
        self,
        account_id: str,
        ids: Sequence[str],
    ) -> Iterator[PluggyTransactionData]:
        """Fetch specific transactions (as announced by ``transactions/updated``)."""
        for start in range(0, len(ids), MAX_IDS_PER_REQUEST):
            batch = ",".join(ids[start : start + MAX_IDS_PER_REQUEST])
            yield from self._paginate("/v2/transactions", {"accountId": account_id, "ids": batch})

    def iter_transactions_from_link(self, link: str) -> Iterator[PluggyTransactionData]:
        """Follow the ``createdTransactionsLink`` of a ``transactions/created`` event.

        The link comes from a webhook body, so it must point at this API's transactions
        endpoint; anything else is refused rather than requested with our API key.
        """
        parsed = urlsplit(link)
        expected = urlsplit(self._base_url)
        if (parsed.scheme, parsed.netloc) != (expected.scheme, expected.netloc) or (
            parsed.path not in _TRANSACTIONS_PATHS
        ):
            raise ValueError(f"refusing to follow unexpected transactions link: {link!r}")
        yield from self._paginate_raw(f"{parsed.path}?{parsed.query}")

    def _paginate(self, path: str, params: dict[str, str]) -> Iterator[PluggyTransactionData]:
        response = self._request("GET", path, params=params)
        yield from self._pages(path, response)

    def _paginate_raw(self, path_with_query: str) -> Iterator[PluggyTransactionData]:
        response = self._request("GET", path_with_query)
        yield from self._pages(path_with_query.split("?")[0], response)

    def _pages(self, path: str, response: httpx.Response) -> Iterator[PluggyTransactionData]:
        while True:
            payload = response.json()
            for entry in payload["results"]:
                yield PluggyTransactionData.model_validate(entry)
            next_query = payload.get("next")
            if not next_query:
                return
            response = self._request("GET", f"{path}{next_query}")

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, str] | None = None,
        json: dict[str, Any] | None = None,
    ) -> httpx.Response:
        response = self._send(method, path, params=params, json=json)
        if response.status_code == 401:
            # The cached key may have been revoked or expired early: renew once and retry.
            self._invalidate_api_key()
            response = self._send(method, path, params=params, json=json)
        if response.is_error:
            raise _to_error(response)
        return response

    def _send(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, str] | None,
        json: dict[str, Any] | None,
    ) -> httpx.Response:
        return self._http.request(
            method,
            path,
            params=params,
            json=json,
            headers={"X-API-KEY": self._get_api_key()},
        )

    def _get_api_key(self) -> str:
        with self._lock:
            if self._api_key is None or time.monotonic() >= self._api_key_expires_at:
                response = self._http.post(
                    "/auth",
                    json={"clientId": self._client_id, "clientSecret": self._client_secret},
                )
                if response.is_error:
                    raise _to_error(response)
                self._api_key = str(response.json()["apiKey"])
                self._api_key_expires_at = time.monotonic() + API_KEY_TTL_SECONDS
            return self._api_key

    def _invalidate_api_key(self) -> None:
        with self._lock:
            self._api_key = None


def _to_error(response: httpx.Response) -> PluggyError:
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    request_id = response.headers.get("x-request-id")
    error = PluggyError(
        response.status_code,
        payload.get("codeDescription"),
        str(payload.get("message", response.reason_phrase)),
        request_id,
    )
    logger.warning(
        "Pluggy request failed: %s %s -> %s %s (x-request-id %s)",
        response.request.method,
        response.request.url.path,
        response.status_code,
        payload.get("codeDescription"),
        request_id,
    )
    return error


@lru_cache
def get_pluggy_client() -> PluggyClient:
    """Process-wide client built from the settings.

    Raises:
        PluggyNotConfiguredError: If ``LUMEN_PLUGGY_CLIENT_ID``/``_SECRET`` are not set.
    """
    settings = get_settings()
    if not settings.pluggy_client_id or not settings.pluggy_client_secret:
        raise PluggyNotConfiguredError("LUMEN_PLUGGY_CLIENT_ID and _SECRET are not set")
    return PluggyClient(
        base_url=settings.pluggy_base_url,
        client_id=settings.pluggy_client_id,
        client_secret=settings.pluggy_client_secret,
    )
