from __future__ import annotations

import platform

from rich.console import Console

from kboscli.cloud import CloudClient, base_url_from_env, load_session
from kboscli.workspace import Workspace


console = Console()


def register(ws: Workspace, device_id: str, device_name: str | None) -> None:
    base_url = base_url_from_env()
    sess = load_session(ws.root)
    if not sess or not sess.token:
        raise SystemExit("Not logged in. Run: kbos auth login")

    payload = {
        "device_id": device_id,
        "device_name": device_name,
        "os": platform.platform(),
        "client_version": "kbos-cli/0.1.0",
    }

    c = CloudClient(base_url=base_url, token=sess.token)
    r = c.register_device(payload)
    console.print(r)
