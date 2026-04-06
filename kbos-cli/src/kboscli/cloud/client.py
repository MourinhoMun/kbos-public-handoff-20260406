from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import httpx


@dataclass(frozen=True)
class CloudConfig:
    base_url: str


@dataclass
class Session:
    token: str
    expires_at: str | None = None


def _session_dir(ws_root: Path) -> Path:
    return ws_root / ".kbos"


def session_path(ws_root: Path) -> Path:
    return _session_dir(ws_root) / "session.json"


def load_session(ws_root: Path) -> Session | None:
    p = session_path(ws_root)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return Session(token=str(data.get("token", "")), expires_at=data.get("expires_at"))
    except Exception:
        return None


def save_session(ws_root: Path, s: Session) -> None:
    d = _session_dir(ws_root)
    d.mkdir(parents=True, exist_ok=True)
    p = session_path(ws_root)
    p.write_text(json.dumps({"token": s.token, "expires_at": s.expires_at}, ensure_ascii=True, indent=2), encoding="utf-8")


def clear_session(ws_root: Path) -> None:
    p = session_path(ws_root)
    if p.exists():
        p.unlink()


def base_url_from_env() -> str:
    return os.environ.get("KBOS_CLOUD_BASE_URL", "").strip().rstrip("/")


class CloudClient:
    def __init__(self, base_url: str, token: str | None = None):
        if not base_url:
            raise RuntimeError("Missing cloud base url. Set env KBOS_CLOUD_BASE_URL (e.g. https://kbos.pengip.com)")
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def register(self, email: str, password: str) -> Session:
        url = self.base_url + "/v1/auth/register"
        r = httpx.post(url, headers={"Content-Type": "application/json"}, json={"email": email, "password": password}, timeout=30.0)
        r.raise_for_status()
        data = r.json()
        return Session(token=str(data["token"]), expires_at=data.get("expires_at"))

    def login(self, email: str, password: str) -> Session:
        url = self.base_url + "/v1/auth/login"
        r = httpx.post(url, headers={"Content-Type": "application/json"}, json={"email": email, "password": password}, timeout=30.0)
        r.raise_for_status()
        data = r.json()
        return Session(token=str(data["token"]), expires_at=data.get("expires_at"))

    def me(self) -> dict:
        url = self.base_url + "/v1/auth/me"
        r = httpx.get(url, headers=self._headers(), timeout=30.0)
        r.raise_for_status()
        return r.json()

    def register_device(self, payload: dict) -> dict:
        url = self.base_url + "/v1/devices/register"
        r = httpx.post(url, headers=self._headers(), json=payload, timeout=30.0)
        r.raise_for_status()
        return r.json()

    def ingest_event(self, payload: dict) -> None:
        url = self.base_url + "/v1/events"
        r = httpx.post(url, headers=self._headers(), json=payload, timeout=30.0)
        r.raise_for_status()
