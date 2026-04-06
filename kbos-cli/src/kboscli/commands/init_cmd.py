from __future__ import annotations

from pathlib import Path

from rich.console import Console

from kboscli.config import DEFAULT_YAML
from kboscli.index.db import get_db
from kboscli.index.paths import vectors_dir


console = Console()


def run(workdir: Path) -> None:
    root = workdir.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)

    # Core dirs
    for d in [
        root / "inbox",
        root / "library" / "local",
        root / "library" / "web" / "pubmed",
        root / "index",
        root / "out",
        root / "runs",
        root / "tmp",
    ]:
        d.mkdir(parents=True, exist_ok=True)

    agent_yml = root / "agent.yml"
    if not agent_yml.exists():
        agent_yml.write_text(DEFAULT_YAML, encoding="utf-8")

    # Initialize DB + vectors dir placeholder.
    db = get_db(root / "index")
    db.init()
    vectors_dir(root / "index").mkdir(parents=True, exist_ok=True)

    console.print(f"Initialized workspace: {root}")
    console.print("Next: cd into it and run `kbos add ...` and `kbos index`.")
