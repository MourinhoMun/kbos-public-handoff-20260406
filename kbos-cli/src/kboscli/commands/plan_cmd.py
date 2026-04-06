from __future__ import annotations

import json

from rich.console import Console

from kboscli.agent.planner import plan_heuristic, plan_with_llm
from kboscli.agent.runlog import finish_run, start_run, trace
from kboscli.config import load_config
from kboscli.llm.openai_chat import OpenAIChatClient
from kboscli.workspace import Workspace


console = Console()


def run(ws: Workspace, request: str, planner: str) -> str:
    if planner not in {"auto", "heuristic", "llm"}:
        raise SystemExit("--planner must be auto|heuristic|llm")

    cfg = load_config(ws.root / "agent.yml")
    llm_cfg = (cfg.get("models", {}) or {}).get("llm", {}) or {}
    llm_enabled = bool(llm_cfg.get("enabled", False))

    use_llm = planner == "llm" or (planner == "auto" and llm_enabled)

    if use_llm:
        model = str(llm_cfg.get("model", "")).strip()
        base_url_env = str(llm_cfg.get("base_url_env", "KBOS_LLM_BASE_URL"))
        api_key_env = str(llm_cfg.get("api_key_env", "KBOS_LLM_API_KEY"))
        timeout_seconds = float(llm_cfg.get("timeout_seconds", 120.0))

        if not model:
            raise SystemExit("models.llm.model is empty; set it in agent.yml")

        client = OpenAIChatClient.from_env(base_url_env=base_url_env, api_key_env=api_key_env, model=model, timeout_seconds=timeout_seconds)
        plan = plan_with_llm(client, request)
        used = True
    else:
        plan = plan_heuristic(request)
        used = False

    run_ctx = start_run(ws, request_text=request, plan=plan, status="planned")
    trace(run_ctx, "plan", "created", f"Planner={'llm' if used else 'heuristic'}")
    finish_run(ws, run_ctx, status="planned")

    console.print(f"Planned run: {run_ctx.uid}")
    console.print(f"Plan file: {ws.rel(run_ctx.dir / 'plan.json')}")
    return run_ctx.uid
