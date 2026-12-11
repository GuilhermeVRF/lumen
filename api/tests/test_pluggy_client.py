import pytest

from app.pluggy.client import PluggyClient, PluggyError
from tests.fake_pluggy import BANK_ACCOUNT_ID, BASE_URL, ITEM_ID, FakePluggy, transaction


def test_should_reuse_api_key_between_calls(pluggy: PluggyClient, fake_pluggy: FakePluggy) -> None:
    pluggy.get_item(ITEM_ID)
    pluggy.list_accounts(ITEM_ID)

    assert fake_pluggy.auth_calls == 1


def test_should_renew_api_key_after_401(pluggy: PluggyClient, fake_pluggy: FakePluggy) -> None:
    pluggy.get_item(ITEM_ID)
    fake_pluggy.fail_status = 401

    with pytest.raises(PluggyError):
        pluggy.get_item(ITEM_ID)

    assert fake_pluggy.auth_calls == 2


def test_should_follow_cursor_until_last_page(
    pluggy: PluggyClient,
    fake_pluggy: FakePluggy,
) -> None:
    fake_pluggy.transactions[BANK_ACCOUNT_ID] = [
        transaction(f"tx-{index}", BANK_ACCOUNT_ID, amount=-index - 1, kind="DEBIT")
        for index in range(5)
    ]

    ids = [row.id for row in pluggy.iter_transactions(BANK_ACCOUNT_ID)]

    assert ids == ["tx-0", "tx-1", "tx-2", "tx-3", "tx-4"]


def test_should_send_date_filter(pluggy: PluggyClient, fake_pluggy: FakePluggy) -> None:
    from datetime import date

    list(pluggy.iter_transactions(BANK_ACCOUNT_ID, date_from=date(2026, 11, 10)))

    assert fake_pluggy.requests[-1].url.params["dateFrom"] == "2026-11-10"


def test_should_fetch_specific_ids(pluggy: PluggyClient) -> None:
    rows = list(pluggy.iter_transactions_by_ids(BANK_ACCOUNT_ID, ["tx-rent"]))

    assert [row.id for row in rows] == ["tx-rent"]


def test_should_follow_created_transactions_link_on_same_host(pluggy: PluggyClient) -> None:
    link = f"{BASE_URL}/v2/transactions?accountId={BANK_ACCOUNT_ID}&createdAtFrom=2026-12-01"

    assert len(list(pluggy.iter_transactions_from_link(link))) == 3


@pytest.mark.parametrize(
    "link",
    [
        "https://evil.example/v2/transactions?accountId=x",
        f"{BASE_URL.replace('https', 'http')}/v2/transactions?accountId=x",
        f"{BASE_URL}/items/{ITEM_ID}",
    ],
)
def test_should_refuse_links_outside_the_transactions_endpoint(
    pluggy: PluggyClient,
    link: str,
) -> None:
    with pytest.raises(ValueError, match="refusing"):
        list(pluggy.iter_transactions_from_link(link))


def test_should_raise_pluggy_error_for_unknown_item(pluggy: PluggyClient) -> None:
    with pytest.raises(PluggyError) as error:
        pluggy.get_item("00000000-0000-0000-0000-000000000000")

    assert error.value.status == 404


def test_should_send_client_user_id_inside_options(
    pluggy: PluggyClient,
    fake_pluggy: FakePluggy,
) -> None:
    import json

    token = pluggy.create_connect_token(client_user_id="7", item_id=ITEM_ID)

    body = json.loads(fake_pluggy.requests[-1].content)
    assert token == "connect-token"
    assert body == {"itemId": ITEM_ID, "options": {"clientUserId": "7"}}
