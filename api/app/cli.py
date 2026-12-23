"""Command-line tasks.

- ``python -m app.cli create-user --email you@example.com --name You``
- ``python -m app.cli register-webhook --public-url https://lumen.example.com``
"""

import argparse
import getpass
import sys

from app.config import get_settings
from app.db import get_session_factory
from app.pluggy.client import PluggyError, PluggyNotConfiguredError, get_pluggy_client
from app.pluggy.registration import register_webhook, webhook_url
from app.services.users import MIN_PASSWORD_LENGTH, UserAlreadyExistsError, create_user


def main(argv: list[str] | None = None) -> int:
    """Parse the command line and run the chosen task; returns the exit code."""
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create-user", help="create the Lumen user")
    create.add_argument("--email", required=True)
    create.add_argument("--name", required=True)
    create.add_argument(
        "--password-stdin",
        action="store_true",
        help="read the password from stdin instead of prompting (for scripts)",
    )

    webhook = commands.add_parser(
        "register-webhook", help="subscribe this server to Pluggy's webhooks"
    )
    webhook.add_argument(
        "--public-url", required=True, help="public base URL, e.g. https://lumen.example.com"
    )

    args = parser.parse_args(argv)
    if args.command == "create-user":
        password = _read_password(from_stdin=args.password_stdin)
        if password is None:
            return 1
        return _create_user(args.email, args.name, password)
    if args.command == "register-webhook":
        return _register_webhook(args.public_url)
    return 1


def _read_password(*, from_stdin: bool) -> str | None:
    if from_stdin:
        return sys.stdin.readline().rstrip("\n")
    password = getpass.getpass(f"Password (min. {MIN_PASSWORD_LENGTH} characters): ")
    if password != getpass.getpass("Repeat password: "):
        print("Passwords do not match.", file=sys.stderr)
        return None
    return password


def _create_user(email: str, name: str, password: str) -> int:
    with get_session_factory()() as session:
        try:
            user = create_user(session, email=email, name=name, password=password)
        except (UserAlreadyExistsError, ValueError) as error:
            print(f"Could not create user: {error}", file=sys.stderr)
            return 1
    print(f"User {user.email} created with the default categories.")
    return 0


def _register_webhook(public_url: str) -> int:
    settings = get_settings()
    if not settings.pluggy_webhook_header_secret and not settings.pluggy_webhook_signing_secret:
        # The endpoint answers 503 without a secret, so every delivery would fail.
        print(
            "Set LUMEN_PLUGGY_WEBHOOK_HEADER_SECRET (or _SIGNING_SECRET) first.",
            file=sys.stderr,
        )
        return 1
    try:
        url = webhook_url(public_url)
        webhook, created = register_webhook(
            get_pluggy_client(), url=url, header_secret=settings.pluggy_webhook_header_secret
        )
    except (ValueError, PluggyNotConfiguredError, PluggyError) as error:
        print(f"Could not register the webhook: {error}", file=sys.stderr)
        return 1
    print(f"Webhook {webhook.id} {'created' if created else 'updated'}: {url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
