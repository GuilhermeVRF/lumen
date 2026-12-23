"""In-memory stand-in for the Pluggy API, served through respx.

Shapes follow the public docs (GET /items/{id}, GET /accounts, GET /v2/transactions with
cursor pagination). Only what Lumen calls is implemented.
"""

import json
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, urlencode

import httpx
import respx

BASE_URL = "https://api.pluggy.test"
ITEM_ID = "a5c763cb-0952-457b-9936-630f79c5b016"
BANK_ACCOUNT_ID = "8a6e2c17-2817-40bb-b03d-546febc6a60a"
CARD_ACCOUNT_ID = "0d5a0de2-9c82-4ea2-af50-31643a632a33"


def item_payload(item_id: str = ITEM_ID, status: str = "UPDATED") -> dict[str, Any]:
    """A ``GET /items/{id}`` body."""
    return {
        "id": item_id,
        "connector": {
            "id": 201,
            "name": "Nubank",
            "imageUrl": "https://cdn.pluggy.test/nubank.svg",
            "primaryColor": "820AD1",
        },
        "status": status,
        "executionStatus": "SUCCESS" if status == "UPDATED" else "USER_AUTHORIZATION_EXPIRED",
        "error": None if status == "UPDATED" else {"code": "USER_AUTHORIZATION_EXPIRED"},
        "consentExpiresAt": "2027-11-14T00:00:00.000Z",
        "lastUpdatedAt": "2026-12-10T09:12:00.000Z",
        "someFieldLumenIgnores": True,
    }


def bank_account(account_id: str = BANK_ACCOUNT_ID, balance: float = 4218.37) -> dict[str, Any]:
    """A checking account entry of ``GET /accounts``."""
    return {
        "id": account_id,
        "type": "BANK",
        "subtype": "CHECKING_ACCOUNT",
        "number": "0001/12345-0",
        "name": "Conta Corrente",
        "marketingName": None,
        "balance": balance,
        "currencyCode": "BRL",
        "itemId": ITEM_ID,
    }


def card_account(account_id: str = CARD_ACCOUNT_ID, balance: float = 2364.9) -> dict[str, Any]:
    """A credit card entry of ``GET /accounts``."""
    return {
        "id": account_id,
        "type": "CREDIT",
        "subtype": "CREDIT_CARD",
        "number": "4412",
        "name": "Nubank Mastercard",
        "marketingName": "Ultravioleta",
        "balance": balance,
        "currencyCode": "BRL",
        "itemId": ITEM_ID,
        "creditData": {
            "creditLimit": 8000,
            "availableCreditLimit": 5635.1,
            "balanceCloseDate": "2026-12-05",
            "balanceDueDate": "2026-12-12",
        },
    }


def transaction(
    transaction_id: str,
    account_id: str,
    *,
    amount: float,
    kind: str,
    date: str = "2026-12-05T00:00:00.000Z",
    description: str = "Compra",
    status: str = "POSTED",
    operation_type: str | None = None,
) -> dict[str, Any]:
    """A ``GET /v2/transactions`` entry; ``kind`` is Pluggy's ``type`` (DEBIT/CREDIT)."""
    return {
        "id": transaction_id,
        "accountId": account_id,
        "description": description,
        "descriptionRaw": None,
        "currencyCode": "BRL",
        "amount": amount,
        "date": date,
        "type": kind,
        "status": status,
        "category": "Groceries",
        "categoryId": "07010000",
        "merchant": None,
        "operationType": operation_type,
    }


# A slice of Pluggy's category tree (descriptions as in Pluggy's docs).
CATEGORY_TREE = [
    {"id": "01000000", "description": "Income", "descriptionTranslated": "Renda"},
    {
        "id": "01010000",
        "description": "Salary",
        "descriptionTranslated": "Salário",
        "parentId": "01000000",
    },
    {"id": "05000000", "description": "Transfers", "descriptionTranslated": "Transferências"},
    {
        "id": "05100000",
        "description": "Credit card payment",
        "descriptionTranslated": "Pagamento de cartão de crédito",
        "parentId": "05000000",
    },
    {"id": "07000000", "description": "Groceries", "descriptionTranslated": "Supermercado"},
    {"id": "17000000", "description": "Housing", "descriptionTranslated": "Moradia"},
    {
        "id": "17030000",
        "description": "Utilities",
        "descriptionTranslated": "Serviços de utilidade pública",
        "parentId": "17000000",
    },
    {"id": "19000000", "description": "Transportation", "descriptionTranslated": "Transporte"},
    {
        "id": "19050000",
        "description": "Taxi and ride-hailing",
        "descriptionTranslated": "Táxi e transporte privado urbano",
        "parentId": "19000000",
    },
]


@dataclass
class FakePluggy:
    """State of the fake API; tests mutate it to simulate changes at Pluggy."""

    items: dict[str, dict[str, Any]] = field(default_factory=dict)
    accounts: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    transactions: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    page_size: int = 2
    auth_calls: int = 0
    deleted_items: list[str] = field(default_factory=list)
    requests: list[httpx.Request] = field(default_factory=list)
    fail_status: int | None = None
    categories: list[dict[str, Any]] = field(default_factory=lambda: list(CATEGORY_TREE))
    category_calls: int = 0
    webhooks: list[dict[str, Any]] = field(default_factory=list)

    def seed_default(self) -> None:
        """One Nubank item with a checking account and a credit card."""
        self.items[ITEM_ID] = item_payload()
        self.accounts[ITEM_ID] = [bank_account(), card_account()]
        self.transactions[BANK_ACCOUNT_ID] = [
            transaction("tx-salary", BANK_ACCOUNT_ID, amount=8500, kind="CREDIT"),
            transaction("tx-rent", BANK_ACCOUNT_ID, amount=-2200, kind="DEBIT"),
            transaction("tx-zero", BANK_ACCOUNT_ID, amount=0, kind="DEBIT"),
        ]
        self.transactions[CARD_ACCOUNT_ID] = [
            transaction(
                "tx-ifood",
                CARD_ACCOUNT_ID,
                amount=54.9,
                kind="DEBIT",
                description="iFood",
                status="PENDING",
                date="2026-12-06T02:30:00.000Z",
            ),
            transaction(
                "tx-bill",
                CARD_ACCOUNT_ID,
                amount=-1980.12,
                kind="CREDIT",
                description="Pagamento recebido",
                operation_type="PAGAMENTO_FATURA",
            ),
        ]

    def install(self, router: respx.MockRouter) -> None:
        """Register the routes on a respx router."""
        router.route(method="POST", path="/auth").mock(side_effect=self._auth)
        router.route(method="POST", path="/connect_token").mock(side_effect=self._connect_token)
        router.route(method="GET", path__regex=r"^/items/(?P<item_id>[^/]+)$").mock(
            side_effect=self._get_item
        )
        router.route(method="DELETE", path__regex=r"^/items/(?P<item_id>[^/]+)$").mock(
            side_effect=self._delete_item
        )
        router.route(method="GET", path="/accounts").mock(side_effect=self._accounts)
        router.route(method="GET", path="/v2/transactions").mock(side_effect=self._transactions)
        router.route(method="GET", path="/categories").mock(side_effect=self._categories)
        router.route(method="GET", path="/webhooks").mock(side_effect=self._list_webhooks)
        router.route(method="POST", path="/webhooks").mock(side_effect=self._create_webhook)
        router.route(method="PATCH", path__regex=r"^/webhooks/(?P<webhook_id>[^/]+)$").mock(
            side_effect=self._update_webhook
        )

    def _auth(self, request: httpx.Request) -> httpx.Response:
        self.auth_calls += 1
        body = json.loads(request.content)
        if body != {"clientId": "client-id", "clientSecret": "client-secret"}:
            return httpx.Response(401, json={"codeDescription": "CLIENT_KEYS_UNAUTHORIZED"})
        return httpx.Response(200, json={"apiKey": f"api-key-{self.auth_calls}"})

    def _connect_token(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(200, json={"accessToken": "connect-token"})

    def _get_item(self, request: httpx.Request, item_id: str) -> httpx.Response:
        if self.fail_status:
            return httpx.Response(self.fail_status, json={"message": "boom"})
        if item_id not in self.items:
            return httpx.Response(404, json={"message": "Item not found"})
        return httpx.Response(200, json=self.items[item_id])

    def _delete_item(self, request: httpx.Request, item_id: str) -> httpx.Response:
        self.deleted_items.append(item_id)
        self.items.pop(item_id, None)
        return httpx.Response(200, json={})

    def _accounts(self, request: httpx.Request) -> httpx.Response:
        item_id = request.url.params["itemId"]
        return httpx.Response(200, json={"results": self.accounts.get(item_id, [])})

    def _categories(self, request: httpx.Request) -> httpx.Response:
        self.category_calls += 1
        page_size = 4
        page = int(request.url.params.get("page", "1"))
        total_pages = max(1, -(-len(self.categories) // page_size))
        results = self.categories[(page - 1) * page_size : page * page_size]
        payload = {
            "page": page,
            "total": len(self.categories),
            "totalPages": total_pages,
            "results": results,
        }
        return httpx.Response(200, json=payload)

    def _list_webhooks(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": self.webhooks})

    def _create_webhook(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        webhook = {"id": f"wh-{len(self.webhooks) + 1}", "disabledAt": None, **body}
        self.webhooks.append(webhook)
        return httpx.Response(200, json=webhook)

    def _update_webhook(self, request: httpx.Request, webhook_id: str) -> httpx.Response:
        webhook = next((entry for entry in self.webhooks if entry["id"] == webhook_id), None)
        if webhook is None:
            return httpx.Response(404, json={"message": "Webhook not found"})
        webhook.update(json.loads(request.content), disabledAt=None)
        return httpx.Response(200, json=webhook)

    def _transactions(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        params = parse_qs(request.url.query.decode())
        account_id = params["accountId"][0]
        rows = list(self.transactions.get(account_id, []))
        if "ids" in params:
            wanted = set(params["ids"][0].split(","))
            rows = [row for row in rows if row["id"] in wanted]
        if "dateFrom" in params:
            rows = [row for row in rows if row["date"][:10] >= params["dateFrom"][0]]
        offset = int(params.get("after", ["0"])[0])
        page = rows[offset : offset + self.page_size]
        has_more = offset + self.page_size < len(rows)
        next_query = None
        if has_more:
            next_params = {key: values[0] for key, values in params.items() if key != "after"}
            next_params["after"] = str(offset + self.page_size)
            next_query = "?" + urlencode(next_params)
        return httpx.Response(200, json={"results": page, "next": next_query})
