"""Claude Code store locations. Parsing is not implemented in M0."""

import os
from pathlib import Path


class ClaudeCodeAdapter:
    name = "claude-code"

    def store_roots(self, home: Path) -> list[Path]:
        override = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
        config = Path(override) if override else home / ".claude"
        projects = os.environ.get("CLAUDE_CODE_PROJECT_DIR_NAME", "").strip() or "projects"
        return [config / projects]
