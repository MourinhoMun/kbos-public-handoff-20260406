from __future__ import annotations

import asyncio
from pathlib import Path

from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.widgets import Footer, Header, Static, Log

from kboscli.workspace import Workspace


class RunTUI(App):
    CSS = """
    #main { height: 1fr; }
    Log { height: 1fr; }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("r", "refresh", "Refresh"),
    ]

    def __init__(self, ws: Workspace):
        super().__init__()
        self.ws = ws
        self.run_id: str | None = None
        self.trace_path: Path | None = None
        self._last_size = 0

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="main"):
            yield Static("Run: (none)", id="run")
            yield Log(highlight=False, auto_scroll=True)
        yield Footer()

    def action_refresh(self) -> None:
        self._last_size = 0

    async def on_mount(self) -> None:
        self.set_interval(0.8, self._tick)

    def _pick_run(self) -> str | None:
        p = self.ws.current_run_file
        if p.exists():
            rid = p.read_text(encoding="utf-8", errors="ignore").strip()
            return rid or None
        return None

    async def _tick(self) -> None:
        rid = self._pick_run()
        if rid != self.run_id:
            self.run_id = rid
            self.trace_path = (self.ws.runs_dir / rid / "trace.jsonl") if rid else None
            self._last_size = 0
            self.query_one("#run", Static).update(f"Run: {rid or '(none)'}")

        log = self.query_one(Log)
        if not self.trace_path or not self.trace_path.exists():
            return

        try:
            size = self.trace_path.stat().st_size
            if size == self._last_size:
                return
            # Read only new bytes.
            with self.trace_path.open("rb") as f:
                f.seek(self._last_size)
                data = f.read()
            self._last_size = size
            text = data.decode("utf-8", errors="ignore")
            for line in text.splitlines():
                log.write(line)
        except Exception as e:
            log.write(f"[tui] error: {e}")


def run_tui(ws: Workspace) -> None:
    RunTUI(ws).run()
