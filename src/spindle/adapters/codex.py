"""Codex CLI store locations. Parsing is not implemented in M0."""

import os
from pathlib import Path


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
