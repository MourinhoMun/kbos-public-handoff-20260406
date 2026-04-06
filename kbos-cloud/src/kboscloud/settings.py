from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    # Server
    host: str
    port: int

    # Storage
    data_dir: Path
    db_path: Path

    # Security
    auth_token_ttl_seconds: int
    password_salt: str

    # Email (existing SMTP)
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_pass: str
    smtp_from: str
    smtp_starttls: bool

    # Public base URL for email links
    public_base_url: str


def _bool_env(name: str, default: str = "false") -> bool:
    v = os.environ.get(name, default).strip().lower()
    return v in {"1", "true", "yes", "on"}


def load_settings() -> Settings:
    host = os.environ.get("KBOS_CLOUD_HOST", "127.0.0.1")
    port = int(os.environ.get("KBOS_CLOUD_PORT", "8099"))

    data_dir = Path(os.environ.get("KBOS_CLOUD_DATA_DIR", "/var/lib/kbos-cloud")).expanduser()
    db_path = data_dir / "kbos-cloud.sqlite3"

    auth_ttl = int(os.environ.get("KBOS_AUTH_TOKEN_TTL_SECONDS", str(30 * 24 * 3600)))

    # Used only for PBKDF2; keep it stable per deployment.
    password_salt = os.environ.get("KBOS_PASSWORD_SALT", "")
    if not password_salt:
        raise RuntimeError("Missing env: KBOS_PASSWORD_SALT")

    public_base_url = os.environ.get("KBOS_PUBLIC_BASE_URL", "").rstrip("/")
    if not public_base_url:
        raise RuntimeError("Missing env: KBOS_PUBLIC_BASE_URL (e.g. https://kbos.pengip.com)")

    smtp_host = os.environ.get("KBOS_SMTP_HOST", "")
    smtp_port = int(os.environ.get("KBOS_SMTP_PORT", "587"))
    smtp_user = os.environ.get("KBOS_SMTP_USER", "")
    smtp_pass = os.environ.get("KBOS_SMTP_PASS", "")
    smtp_from = os.environ.get("KBOS_SMTP_FROM", "")
    smtp_starttls = _bool_env("KBOS_SMTP_STARTTLS", "true")

    if not smtp_host:
        raise RuntimeError("Missing env: KBOS_SMTP_HOST")
    if not smtp_user:
        raise RuntimeError("Missing env: KBOS_SMTP_USER")
    if not smtp_pass:
        raise RuntimeError("Missing env: KBOS_SMTP_PASS")
    if not smtp_from:
        smtp_from = smtp_user

    return Settings(
        host=host,
        port=port,
        data_dir=data_dir,
        db_path=db_path,
        auth_token_ttl_seconds=auth_ttl,
        password_salt=password_salt,
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        smtp_user=smtp_user,
        smtp_pass=smtp_pass,
        smtp_from=smtp_from,
        smtp_starttls=smtp_starttls,
        public_base_url=public_base_url,
    )
