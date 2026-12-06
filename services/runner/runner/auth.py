"""HMAC request signing shared by the API (signer) and the runner (verifier).

signature = HMAC-SHA256(secret, f"{timestamp}\n{METHOD}\n{path}\n{sha256(body)}")
Headers: X-Runner-Timestamp (unix seconds), X-Runner-Signature ("v1=" + hex digest).
"""

from __future__ import annotations

import hashlib
import hmac
import time

TIMESTAMP_HEADER = "x-runner-timestamp"
SIGNATURE_HEADER = "x-runner-signature"


def compute_signature(secret: str, timestamp: str, method: str, path: str, body: bytes) -> str:
    body_hash = hashlib.sha256(body).hexdigest()
    message = f"{timestamp}\n{method.upper()}\n{path}\n{body_hash}".encode()
    return "v1=" + hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def verify_signature(
    secret: str,
    timestamp: str | None,
    signature: str | None,
    method: str,
    path: str,
    body: bytes,
    max_age_seconds: int,
    now: float | None = None,
) -> bool:
    if not timestamp or not signature or not timestamp.isdigit():
        return False
    current = time.time() if now is None else now
    if abs(current - int(timestamp)) > max_age_seconds:
        return False
    expected = compute_signature(secret, timestamp, method, path, body)
    return hmac.compare_digest(expected, signature)
