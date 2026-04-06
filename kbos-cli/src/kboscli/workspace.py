from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Workspace:
    root: Path

    @staticmethod
    def find_root(start: Path) -> Path | None:
        p = start.resolve()
        for parent in [p, *p.parents]:
            if (parent / "agent.yml").is_file() and (parent / "index").is_dir():
                return parent
        return None

    @classmethod
    def from_cwd(cls, must_exist: bool = True) -> "Workspace":
        root = cls.find_root(Path.cwd())
        if root is None:
            if must_exist:
                raise SystemExit("Not inside a kbos workspace (missing agent.yml). Run: kbos init <dir>")
            return None  # type: ignore[return-value]
        return cls(root=root)

    def rel(self, path: Path) -> Path:
        return path.resolve().relative_to(self.root.resolve())

    def ensure_within(self, path: Path) -> Path:
        rp = path.resolve()
        root = self.root.resolve()
        try:
            rp.relative_to(root)
        except ValueError as e:
            raise SystemExit(f"Refuse to write outside workspace: {rp}") from e
        return rp

    # Common dirs
    @property
    def inbox_dir(self) -> Path:
        return self.root / "inbox"

    @property
    def library_dir(self) -> Path:
        return self.root / "library"

    @property
    def out_dir(self) -> Path:
        return self.root / "out"

    @property
    def runs_dir(self) -> Path:
        return self.root / "runs"

    @property
    def index_dir(self) -> Path:
        return self.root / "index"

    @property
    def tmp_dir(self) -> Path:
        return self.root / "tmp"

    @property
    def current_run_file(self) -> Path:
        return self.runs_dir / ".current"
