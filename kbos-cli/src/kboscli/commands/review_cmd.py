from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from rich.console import Console
from slugify import slugify

from kboscli.agent.runlog import finish_run, start_run, trace
from kboscli.commands import pubmed_cmd
from kboscli.commands.search_cmd import SearchHit, run as search_run
from kboscli.config import load_config
from kboscli.index.db import get_db
from kboscli.workspace import Workspace


console = Console()


def _format_cite(doc_rel: str, locator: dict) -> str:
    parts = [doc_rel]
    if "page_start" in locator:
        parts.append(f"p.{locator.get('page_start')}")
    if "paragraph" in locator:
        parts.append(f"para.{locator.get('paragraph')}")
    return ":".join(parts)


def _default_out(ws: Workspace, topic: str) -> Path:
    day = datetime.now().strftime("%Y-%m-%d")
    slug = slugify(topic)[:60] or "topic"
    return ws.out_dir / day / f"review_{slug}"


def _compose_review_outline(topic: str, style: str, hits: list[SearchHit]) -> str:
    # Grounded outline (no LLM). The goal is trust + repeatability.
    lines: list[str] = []
    lines.append(f"# {topic} ({style})\n")

    lines.append("## 1. 研究背景与问题定义\n")
    lines.append("- (待补充) 该主题的临床/科研背景是什么？\n")

    lines.append("## 2. 关键发现（基于本地资料检索）\n")
    for h in hits[:8]:
        cite = _format_cite(h.doc_rel_path, h.locator)
        snippet = h.text.replace("\n", " ").strip()
        if len(snippet) > 260:
            snippet = snippet[:260] + "..."
        lines.append(f"- {snippet}  \n  - 引用：`{cite}`")

    lines.append("\n## 3. 争议点与研究空白（MVP 仅列出待分析项）\n")
    lines.append("- (待分析) 不同研究之间的结论是否一致？可能的异质性来源？\n")
    lines.append("- (待分析) 目前证据的局限：样本量、偏倚、随访时间、终点指标等\n")

    lines.append("## 4. 建议的综述结构\n")
    lines.append("1) 引言\n2) 方法与检索策略（可选）\n3) 证据分层与结果综述\n4) 讨论：争议与机制\n5) 结论与未来方向\n")

    lines.append("\n## 5. 来源清单（Top hits）\n")
    for h in hits:
        cite = _format_cite(h.doc_rel_path, h.locator)
        title = h.doc_title or ""
        lines.append(f"- `{cite}` {title}")

    return "\n".join(lines).strip() + "\n"


def _append_references(md: str, hits: list[SearchHit]) -> str:
    # Build a map from cite token -> title.
    cite_to_title: dict[str, str] = {}
    for h in hits:
        cite = _format_cite(h.doc_rel_path, h.locator)
        cite_to_title[cite] = (h.doc_title or "").strip()

    tokens = re.findall(r"\[CITE:([^\]]+)\]", md)
    seen: list[str] = []
    for t in tokens:
        if t not in seen:
            seen.append(t)

    if not seen:
        raise RuntimeError("LLM output contains no [CITE:...] tokens")

    # Avoid duplicating if model already wrote a References section.
    if re.search(r"^##\s+References\b", md, flags=re.MULTILINE):
        return md

    lines: list[str] = []
    lines.append(md.rstrip())
    lines.append("\n## References\n")
    for t in seen:
        title = cite_to_title.get(t, "")
        if title:
            lines.append(f"- [CITE:{t}] {title}")
        else:
            lines.append(f"- [CITE:{t}]")

    return "\n".join(lines).strip() + "\n"


def _compose_review_llm(ws: Workspace, cfg: dict, topic: str, style: str, hits: list[SearchHit]) -> str:
    from kboscli.llm.openai_chat import OpenAIChatClient

    llm_cfg = (cfg.get("models", {}) or {}).get("llm", {}) or {}
    base_url_env = str(llm_cfg.get("base_url_env", "KBOS_LLM_BASE_URL"))
    api_key_env = str(llm_cfg.get("api_key_env", "KBOS_LLM_API_KEY"))
    model = str(llm_cfg.get("model", "")).strip()
    timeout_seconds = float(llm_cfg.get("timeout_seconds", 120.0))

    if not model:
        raise RuntimeError("models.llm.model is empty (set it in agent.yml)")

    client = OpenAIChatClient.from_env(base_url_env=base_url_env, api_key_env=api_key_env, model=model, timeout_seconds=timeout_seconds)

    system = (
        "You are a careful research writing assistant for clinicians and academics. "
        "You must stay grounded in the provided sources. "
        "When you state a factual claim, you MUST cite one or more sources using the exact citation tokens like [CITE:...]. "
        "Write in Chinese unless the user explicitly asks otherwise."
    )

    # Build a compact source pack: snippet + required cite token.
    blocks: list[str] = []
    for i, h in enumerate(hits[:12], start=1):
        cite = _format_cite(h.doc_rel_path, h.locator)
        snippet = h.text.strip()
        if len(snippet) > 1200:
            snippet = snippet[:1200] + "..."
        blocks.append(
            "\n".join(
                [
                    f"SOURCE {i}",
                    f"CITE_TOKEN: [CITE:{cite}]",
                    "TEXT:",
                    snippet,
                ]
            )
        )

    user = (
        f"Topic: {topic}\n"
        f"Style: {style} (academic|readable|slides)\n\n"
        "Task: Write a well-structured review draft. Requirements:\n"
        "1) Use only the provided SOURCE texts as evidence.\n"
        "2) Every factual claim must end with one or more cite tokens like [CITE:...].\n"
        "3) If evidence is insufficient, say so explicitly (no hallucination).\n"
        "4) Output Markdown only. Do NOT include a References section; it will be added automatically.\n\n"
        "SOURCES:\n\n"
        + "\n\n---\n\n".join(blocks)
    )

    md = client.complete_markdown(system=system, user=user, temperature=0.2)
    md = _append_references(md, hits)

    # Audit: store what we sent (snippets only) and the response.
    run_id = None
    try:
        run_id = ws.current_run_file.read_text(encoding="utf-8").strip()
    except Exception:
        run_id = None

    if run_id:
        run_dir = ws.runs_dir / run_id
        try:
            (run_dir / "llm_request.txt").write_text(user, encoding="utf-8")
            (run_dir / "llm_response.md").write_text(md, encoding="utf-8")
        except Exception:
            pass

    return md


def compose_review(ws: Workspace, cfg: dict, *, topic: str, style: str, hits: list[SearchHit], llm: str) -> str:
    llm_cfg = (cfg.get("models", {}) or {}).get("llm", {}) or {}
    cfg_llm_enabled = bool(llm_cfg.get("enabled", False))
    use_llm = (llm == "on") or (llm == "auto" and cfg_llm_enabled)

    if use_llm:
        return _compose_review_llm(ws, cfg, topic, style, hits)
    return _compose_review_outline(topic, style, hits)


def run(ws: Workspace, topic: str, style: str, web: str, llm: str, out_dir: Path | None) -> None:
    if style not in {"academic", "readable", "slides"}:
        raise SystemExit("--style must be academic|readable|slides")
    if web not in {"off", "pubmed"}:
        raise SystemExit("--web must be off|pubmed")
    if llm not in {"auto", "off", "on"}:
        raise SystemExit("--llm must be auto|off|on")

    cfg = load_config(ws.root / "agent.yml")

    plan = {
        "schema_version": 1,
        "goal": f"review: {topic}",
        "policies": {
            "network": bool(cfg.get("web", {}).get("enabled", False)),
            "cloud_send_policy": cfg.get("privacy", {}).get("cloud_send_policy", "snippets_only"),
        },
        "steps": [
            {"id": "retrieve", "tool": "retrieve.hybrid", "args": {"query": topic, "top_k": 12}},
            {"id": "compose", "tool": "compose.review", "args": {"style": style}},
            {"id": "archive", "tool": "archive.out", "args": {}},
        ],
    }

    request_text = f"review {topic} --style {style} --web {web}"
    run_ctx = start_run(ws, request_text=request_text, plan=plan)

    try:
        trace(run_ctx, "retrieve", "start", f"Searching local knowledge: {topic}")

        if web == "pubmed":
            trace(run_ctx, "web", "start", "Fetching PubMed (explicit)")
            # User explicitly requested web=pubmed.
            pubmed_cmd.run(ws, query=topic, max_results=8, since="5y", yes=True)
            trace(run_ctx, "web", "done", "PubMed fetch complete")

        hits = search_run(ws, query=topic, k=12, mode="hybrid")
        trace(run_ctx, "retrieve", "done", f"Retrieved {len(hits)} chunks")

        trace(run_ctx, "compose", "start", "Composing review")
        try:
            md = compose_review(ws, cfg, topic=topic, style=style, hits=hits, llm=llm)
            trace(run_ctx, "compose", "done", "Compose done")
        except Exception as e:
            trace(run_ctx, "compose", "warn", f"Compose failed, fallback to outline: {e}")
            md = _compose_review_outline(topic, style, hits)
            trace(run_ctx, "compose", "done", "Outline compose done")

        out_root = out_dir.resolve() if out_dir else _default_out(ws, topic)
        ws.ensure_within(out_root)
        out_root.mkdir(parents=True, exist_ok=True)

        review_path = out_root / "review.md"
        review_path.write_text(md, encoding="utf-8")

        sources = []
        for h in hits:
            sources.append(
                {
                    "doc_uid": h.doc_uid,
                    "doc_rel_path": h.doc_rel_path,
                    "locator": h.locator,
                    "chunk_id": h.chunk_id,
                    "score": h.fused,
                }
            )

        (out_root / "sources.json").write_text(json.dumps(sources, ensure_ascii=True, indent=2), encoding="utf-8")
        meta = {
            "topic": topic,
            "style": style,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "run_id": run_ctx.uid,
        }
        (out_root / "meta.json").write_text(json.dumps(meta, ensure_ascii=True, indent=2), encoding="utf-8")

        # Record sources for audit.
        db = get_db(ws.index_dir)
        conn = db.connect()
        try:
            for s in sources:
                conn.execute(
                    "INSERT OR IGNORE INTO run_sources(run_uid, source_kind, document_uid, url, locator_json, snippet_hash, captured_at) VALUES(?,?,?,?,?,?,?)",
                    (
                        run_ctx.uid,
                        "local_chunk",
                        str(s["doc_uid"]),
                        None,
                        json.dumps(s["locator"], ensure_ascii=True),
                        str(s["chunk_id"]),
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )
            conn.commit()
        finally:
            conn.close()

        trace(run_ctx, "archive", "done", f"Wrote output: {ws.rel(out_root)}")
        finish_run(ws, run_ctx, status="ok", out_rel_dir=str(ws.rel(out_root)))
        console.print(f"Wrote review to: {review_path}")

    except Exception as e:
        trace(run_ctx, "error", "exception", str(e))
        finish_run(ws, run_ctx, status="error")
        raise
