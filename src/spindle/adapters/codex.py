"""Codex CLI store locations and rollout discovery."""

import os
from collections.abc import Iterator
from pathlib import Path

from spindle.adapters.protocol import Adapter


class CodexAdapter:
    name = "codex"

    def store_roots(self, home: Path) -> list[Path]:
        override = os.environ.get("CODEX_HOME", "").strip()
        root = Path(override) if override else home / ".codex"
        return [
            root / "sessions",
            root / "archived_sessions",
            root / "session_index.jsonl",
        ]


def iter_rollout_paths(adapter: Adapter, home: Path) -> Iterator[Path]:
    """Yield rollout JSONL paths under sessions and archived_sessions."""
    for root in adapter.store_roots(home):
        if root.suffix == ".jsonl":
            continue
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("rollout-*.jsonl")):
            if path.is_file():
                yield path
        for path in sorted(root.rglob("*.jsonl")):
            if path.is_file() and path.name.startswith("rollout-"):
                yield path
