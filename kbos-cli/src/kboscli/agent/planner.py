from __future__ import annotations

import json
from dataclasses import dataclass

from kboscli.llm.openai_chat import OpenAIChatClient


@dataclass
class PlanResult:
    plan: dict
    used_llm: bool


PLAN_SYSTEM = (
    "You are a planning assistant for a workspace-native research agent. "
    "Convert the user's natural-language request into a strict JSON plan. "
    "Return JSON only, no markdown, no extra text."
)


def plan_with_llm(client: OpenAIChatClient, request: str) -> dict:
    schema_hint = {
        "schema_version": 1,
        "kind": "review",
        "goal": "string",
        "args": {"topic": "string", "style": "academic|readable|slides", "web": "off|pubmed", "llm": "auto|off|on"},
        "steps": [
            {"id": "retrieve", "tool": "retrieve.hybrid", "args": {"query": "string", "top_k": 12}},
            {"id": "compose", "tool": "compose.review", "args": {"style": "academic", "llm": "auto"}},
            {"id": "archive", "tool": "archive.out", "args": {"kind": "review"}},
        ],
    }

    user = (
        "User request:\n"
        + request.strip()
        + "\n\n"
        + "Plan JSON schema (example):\n"
        + json.dumps(schema_hint, ensure_ascii=True)
        + "\n\n"
        + "Rules:\n"
        + "- Use kind=review for review/综述/科研综述 tasks.\n"
        + "- Default style=academic, web=off, llm=auto.\n"
        + "- steps must include retrieve, compose, archive in that order.\n"
    )

    text = client.complete_markdown(system=PLAN_SYSTEM, user=user, temperature=0.0)
    try:
        return json.loads(text)
    except Exception as e:
        raise RuntimeError(f"Planner returned non-JSON: {e}")


def plan_heuristic(request: str) -> dict:
    # MVP heuristic planner: treat any request as a review plan.
    topic = request.strip()
    return {
        "schema_version": 1,
        "kind": "review",
        "goal": request.strip(),
        "args": {"topic": topic, "style": "academic", "web": "off", "llm": "auto"},
        "steps": [
            {"id": "retrieve", "tool": "retrieve.hybrid", "args": {"query": topic, "top_k": 12}},
            {"id": "compose", "tool": "compose.review", "args": {"style": "academic", "llm": "auto"}},
            {"id": "archive", "tool": "archive.out", "args": {"kind": "review"}},
        ],
    }
