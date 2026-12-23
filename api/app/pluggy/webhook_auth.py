"""Checks that a webhook request really comes from Pluggy."""

import hashlib
import hmac
import re
import time

SIGNATURE_HEADER = "X-Pluggy-Signature"
# Custom header configured on the Dashboard webhook ("headers"), carrying a shared secret.
SECRET_HEADER = "X-Lumen-Webhook-Secret"
TOLERANCE_SECONDS = 5 * 60

_TIMESTAMP = re.compile(r"[0-9]{1,12}\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def is_signature_valid(
    raw_body: bytes,
    header: str | None,
    secret: str,
    now: float | None = None,
) -> bool:
    """Verify ``X-Pluggy-Signature: t=<unix>,v1=<hex hmac-sha256("<t>.<body>")>``.

    Follows Pluggy's reference implementation: strict parsing of the untrusted header,
    a 5-minute window against replays, and a constant-time comparison.
    """
    parts: dict[str, str] = {}
    for part in (header or "").split(","):
        key, separator, value = part.partition("=")
        if separator:
            parts[key.strip()] = value.strip()
    timestamp = parts.get("t", "")
    received = parts.get("v1", "")
    if not _TIMESTAMP.match(timestamp) or not _DIGEST.match(received):
        return False
    current = time.time() if now is None else now
    if abs(int(current) - int(timestamp)) > TOLERANCE_SECONDS:
        return False
    signed = timestamp.encode() + b"." + raw_body
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, received)


def is_shared_secret_valid(header: str | None, secret: str) -> bool:
    """Constant-time comparison of the custom secret header."""
    return header is not None and hmac.compare_digest(header.encode(), secret.encode())
