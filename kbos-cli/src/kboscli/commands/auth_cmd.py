from __future__ import annotations

from rich.console import Console

from kboscli.cloud import CloudClient, base_url_from_env, clear_session, load_session, save_session
from kboscli.workspace import Workspace


console = Console()


def login(ws: Workspace, email: str, password: str, register: bool) -> None:
    base_url = base_url_from_env()
    c = CloudClient(base_url=base_url)
    s = c.register(email, password) if register else c.login(email, password)
    save_session(ws.root, s)
    console.print("Auth OK")


def logout(ws: Workspace) -> None:
    clear_session(ws.root)
    console.print("Logged out")


def whoami(ws: Workspace) -> None:
    base_url = base_url_from_env()
    sess = load_session(ws.root)
    if not sess or not sess.token:
        console.print("Not logged in")
        return
    c = CloudClient(base_url=base_url, token=sess.token)
    me = c.me()
    console.print(me)
