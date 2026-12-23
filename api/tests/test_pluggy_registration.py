import pytest

from app import cli
from app.config import get_settings
from app.pluggy.client import PluggyClient
from app.pluggy.registration import register_webhook, webhook_url
from tests.fake_pluggy import FakePluggy

URL = "https://lumen.example.com/api/webhooks/pluggy"


def test_should_build_webhook_url_from_public_url() -> None:
    assert webhook_url("https://lumen.example.com/") == URL


@pytest.mark.parametrize("public_url", ["http://lumen.example.com", "lumen.example.com", ""])
def test_should_reject_url_that_is_not_https(public_url: str) -> None:
    with pytest.raises(ValueError, match="https"):
        webhook_url(public_url)


def test_should_create_webhook_with_secret_header(
    pluggy: PluggyClient, fake_pluggy: FakePluggy
) -> None:
    webhook, created = register_webhook(pluggy, url=URL, header_secret="s3cret")

    assert created
    assert webhook.event == "all"
    assert fake_pluggy.webhooks == [
        {
            "id": webhook.id,
            "disabledAt": None,
            "event": "all",
            "url": URL,
            "headers": {"X-Lumen-Webhook-Secret": "s3cret"},
        }
    ]


def test_should_update_existing_webhook_instead_of_duplicating(
    pluggy: PluggyClient, fake_pluggy: FakePluggy
) -> None:
    first, _ = register_webhook(pluggy, url=URL, header_secret="old")
    fake_pluggy.webhooks[0]["disabledAt"] = "2026-12-01T00:00:00.000Z"

    second, created = register_webhook(pluggy, url=URL, header_secret="new")

    assert not created
    assert second.id == first.id
    assert second.disabled_at is None
    assert len(fake_pluggy.webhooks) == 1
    assert fake_pluggy.webhooks[0]["headers"] == {"X-Lumen-Webhook-Secret": "new"}


def test_should_keep_webhooks_of_other_urls(pluggy: PluggyClient, fake_pluggy: FakePluggy) -> None:
    register_webhook(pluggy, url="https://old.example.com/api/webhooks/pluggy", header_secret="x")

    _, created = register_webhook(pluggy, url=URL, header_secret="x")

    assert created
    assert len(fake_pluggy.webhooks) == 2


def test_cli_should_register_webhook(
    pluggy: PluggyClient,
    fake_pluggy: FakePluggy,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(cli, "get_pluggy_client", lambda: pluggy)

    assert cli.main(["register-webhook", "--public-url", "https://lumen.example.com"]) == 0

    assert fake_pluggy.webhooks[0]["headers"] == {"X-Lumen-Webhook-Secret": "header-secret"}
    assert f"created: {URL}" in capsys.readouterr().out


def test_cli_should_refuse_without_webhook_secret(
    pluggy: PluggyClient,
    fake_pluggy: FakePluggy,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, "get_pluggy_client", lambda: pluggy)
    get_settings().pluggy_webhook_header_secret = ""

    assert cli.main(["register-webhook", "--public-url", "https://lumen.example.com"]) == 1
    assert fake_pluggy.webhooks == []


def test_cli_should_reject_http_url(
    pluggy: PluggyClient, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "get_pluggy_client", lambda: pluggy)

    assert cli.main(["register-webhook", "--public-url", "http://lumen.example.com"]) == 1
    assert "https" in capsys.readouterr().err
