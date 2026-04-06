from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone


def new_token() -> str:
    return secrets.token_urlsafe(32)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def utc_expiry_iso(ttl_seconds: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)).replace(microsecond=0).isoformat()
