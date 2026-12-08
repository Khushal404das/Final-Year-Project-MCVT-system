"""University CCTV gateway (MediaMTX behind NUtomate CCTV Manager).

The gateway serves each camera as HLS at ``<hls_base>/<path>/index.m3u8`` and lets a request in
only with a valid ``cctv_token`` query parameter. NUtomate's MediaMTX auth hook
(``public.php?m=cctv_manager&p=mediamtx_auth``) accepts a token of the form

    <expiry unix time>.<16 random hex>.<HMAC-SHA256(secret, "<path>|<expiry>|<random>") as hex>

which is exactly what CCTV Manager itself issues to its own camera grid (checked against its
tokens). The secret is NUtomate's ``gateway_auth_secret``; it is read from the environment
(``MCVT_GATEWAY_SECRET`` in ``.env``), never from config.yaml or the code.

A camera is configured in ``cameras.sources`` with ``gateway_path`` instead of ``source``; its
stream address is built (with a fresh token) every time the stream is opened, and the reader
reopens it before the token expires (``cameras.gateway.reopen_seconds``).
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from urllib.parse import quote

PREFIX = "gateway:"


def is_gateway(source: str) -> bool:
    return str(source).startswith(PREFIX)


def make_token(path: str, secret: str, ttl_seconds: int = 900, now: float | None = None) -> str:
    """A ``cctv_token`` for one gateway path, valid for ``ttl_seconds``."""
    expiry = str(int(now if now is not None else time.time()) + int(ttl_seconds))
    nonce = secrets.token_hex(8)
    sig = hmac.new(secret.encode("utf-8"), f"{path}|{expiry}|{nonce}".encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{expiry}.{nonce}.{sig}"


def signed_url(source: str, hls_base: str, ttl_seconds: int = 900, playlist: str = "index.m3u8") -> str:
    """Turn ``gateway:<path>`` into the HLS address with a fresh token."""
    path = source[len(PREFIX):].strip("/")
    secret = os.environ.get("MCVT_GATEWAY_SECRET", "")
    if not secret:
        raise RuntimeError("MCVT_GATEWAY_SECRET is not set (add it to .env) - the university gateway needs it")
    token = make_token(path, secret, ttl_seconds)
    return f"{hls_base.rstrip('/')}/{quote(path)}/{playlist}?cctv_token={token}"


def redact(url: str) -> str:
    """The address without its token, for log messages."""
    return url.split("?cctv_token=", 1)[0]
