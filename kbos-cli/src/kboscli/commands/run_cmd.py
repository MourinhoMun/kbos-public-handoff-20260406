from __future__ import annotations

import json
from pathlib import Path

from rich.console import Console

from kboscli.agent.runner import run_plan
from kboscli.agent.runlog import RunContext, start_run, trace
from kboscli.workspace import Workspace


console = Console()


def run(ws: Workspace, run_id: str | None, plan_path: Path | None) -> str:
    if bool(run_id) == bool(plan_path):
        raise SystemExit("Provide exactly one of --run or --plan")

    if run_id:
        run_dir = ws.runs_dir / run_id
        p = run_dir / "plan.json"
        if not p.exists():
            raise SystemExit(f"Missing plan.json for run: {run_id}")
        plan = json.loads(p.read_text(encoding="utf-8"))
        trace(RunContext(uid=run_id, dir=run_dir), "run", "start", "Executing existing plan")
        rid = run_plan(ws, request_text=f"run {run_id}", plan=plan, create_run=False, run_id=run_id)
        console.print(f"Run complete: {rid}")
        return rid

    # plan_path case
    plan_abs = plan_path.expanduser().resolve()
    plan = json.loads(plan_abs.read_text(encoding="utf-8"))
    request_text = f"run plan {plan_abs}"
    run_ctx = start_run(ws, request_text=request_text, plan=plan, status="running")
    trace(run_ctx, "run", "start", "Executing plan file")

    rid = run_plan(ws, request_text=request_text, plan=plan, create_run=False, run_id=run_ctx.uid)
    console.print(f"Run complete: {rid}")
    return rid
