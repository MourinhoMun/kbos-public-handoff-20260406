from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from kboscli.workspace import Workspace
from kboscli.commands import add_cmd, index_cmd, search_cmd, init_cmd, pubmed_cmd, review_cmd, status_cmd, tui_cmd, plan_cmd, run_cmd, auth_cmd, device_cmd

app = typer.Typer(add_completion=False, help="kbos: workspace-native knowledge agent")
console = Console()


@app.command("init")
def init(workdir: Path = typer.Argument(..., help="Workspace directory")):
    init_cmd.run(workdir)


@app.command("add")
def add(
    paths: list[Path] = typer.Argument(..., exists=True, dir_okay=True, file_okay=True),
    to: str = typer.Option("inbox", "--to", help="Target area: inbox|library"),
    copy: bool = typer.Option(True, "--copy/--no-copy", help="Copy into workspace"),
):
    ws = Workspace.from_cwd()
    add_cmd.run(ws, paths, to=to, copy=copy)


@app.command("index")
def index(
    incremental: bool = typer.Option(True, "--incremental/--full", help="Incremental indexing"),
    rebuild_vector: bool = typer.Option(False, "--rebuild-vector", help="Rebuild vector index from scratch"),
):
    ws = Workspace.from_cwd()
    index_cmd.run(ws, incremental=incremental, rebuild_vector=rebuild_vector)


@app.command("search")
def search(
    query: str = typer.Argument(..., help="Search query"),
    k: int = typer.Option(10, "-k", help="Top K"),
    mode: str = typer.Option("hybrid", "--mode", help="fts|vector|hybrid"),
    cite: bool = typer.Option(True, "--cite/--no-cite", help="Show citations"),
):
    ws = Workspace.from_cwd()
    results = search_cmd.run(ws, query=query, k=k, mode=mode)
    search_cmd.render_results(ws, results, cite=cite)


@app.command("pubmed")
def pubmed(
    query: str = typer.Argument(..., help="PubMed query"),
    max_results: int = typer.Option(20, "--max", help="Max results"),
    since: str = typer.Option("5y", "--since", help="e.g. 1y, 5y, 10y"),
    yes: bool = typer.Option(False, "--yes", help="Skip network confirmation"),
):
    ws = Workspace.from_cwd()
    pubmed_cmd.run(ws, query=query, max_results=max_results, since=since, yes=yes)


@app.command("plan")
def plan(
    request: str = typer.Argument(..., help="Natural language request"),
    planner: str = typer.Option("auto", "--planner", help="auto|heuristic|llm"),
):
    ws = Workspace.from_cwd()
    plan_cmd.run(ws, request=request, planner=planner)


@app.command("run")
def run(
    run_id: Optional[str] = typer.Option(None, "--run", help="Existing run id"),
    plan_path: Optional[Path] = typer.Option(None, "--plan", help="Plan JSON file"),
):
    ws = Workspace.from_cwd()
    run_cmd.run(ws, run_id=run_id, plan_path=plan_path)


@app.command("auth")
def auth(
    action: str = typer.Argument(..., help="login|register|logout|whoami"),
    email: Optional[str] = typer.Option(None, "--email", help="Email for login/register"),
    password: Optional[str] = typer.Option(None, "--password", help="Password for login/register"),
):
    ws = Workspace.from_cwd()
    if action not in {"login", "register", "logout", "whoami"}:
        raise SystemExit("auth action must be login|register|logout|whoami")
    if action in {"login", "register"}:
        if not email or not password:
            raise SystemExit("--email and --password required")
        auth_cmd.login(ws, email=email, password=password, register=(action == "register"))
    elif action == "logout":
        auth_cmd.logout(ws)
    else:
        auth_cmd.whoami(ws)


@app.command("device")
def device(
    action: str = typer.Argument(..., help="register"),
    device_id: str = typer.Option(..., "--id", help="Device id"),
    name: Optional[str] = typer.Option(None, "--name", help="Device name"),
):
    ws = Workspace.from_cwd()
    if action != "register":
        raise SystemExit("device action must be register")
    device_cmd.register(ws, device_id=device_id, device_name=name)


@app.command("review")
def review(
    topic: str = typer.Argument(..., help="Review topic"),
    style: str = typer.Option("academic", "--style", help="academic|readable|slides"),
    web: str = typer.Option("off", "--web", help="off|pubmed"),
    llm: str = typer.Option("auto", "--llm", help="auto|off|on (use configured Codex/LLM for drafting)"),
    out: Optional[Path] = typer.Option(None, "--out", help="Override output dir"),
):
    ws = Workspace.from_cwd()
    review_cmd.run(ws, topic=topic, style=style, web=web, llm=llm, out_dir=out)


@app.command("status")
def status(run_id: Optional[str] = typer.Option(None, "--run", help="Run id")):
    ws = Workspace.from_cwd()
    status_cmd.run(ws, run_id=run_id)


@app.command("tui")
def tui():
    ws = Workspace.from_cwd()
    tui_cmd.run(ws)


@app.command("doctor")
def doctor():
    """Quick sanity checks for dependencies."""
    ws = Workspace.from_cwd(must_exist=False)
    info = {
        "workspace": str(ws.root) if ws else None,
    }
    console.print_json(json.dumps(info))


if __name__ == "__main__":
    app()
