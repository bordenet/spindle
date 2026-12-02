"""Grok Build store locations. Parsing is not implemented in M0."""

import os
from pathlib import Path


class GrokBuildAdapter:
    name = "grok-build"

    def store_roots(self, home: Path) -> list[Path]:
        override = os.environ.get("GROK_HOME", "").strip()
        root = Path(override) if override else home / ".grok"
        return [root / "sessions", root / "grok.db", root / "skills"]
