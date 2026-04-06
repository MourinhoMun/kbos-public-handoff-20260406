from __future__ import annotations

from kboscli.ui.tui import run_tui
from kboscli.workspace import Workspace


def run(ws: Workspace) -> None:
    run_tui(ws)
