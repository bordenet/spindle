"""Augment store locations: the Auggie CLI and the VS Code extension."""

import os
import sys
from pathlib import Path


def _cli_root(home: Path, *variables: str) -> Path:
    for variable in variables:
        value = os.environ.get(variable, "").strip()
        if value:
            return Path(value).expanduser()
    return home / ".augment"


def _vscode_user_dir(home: Path) -> Path:
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "Code" / "User"
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA", "").strip()
        base = Path(appdata) if appdata else home / "AppData" / "Roaming"
        return base / "Code" / "User"
    return home / ".config" / "Code" / "User"


class AugmentAdapter:
    name = "augment"

    def sessions_v2_root(self, home: Path) -> Path:
        """CLI JSONL store: one directory per working directory, one file per session."""
        return _cli_root(home, "AUGGIE_CODING_AGENT_DIR", "AUGMENT_CACHE_DIR") / "sessions-v2"

    def legacy_root(self, home: Path) -> Path:
        """Older CLI store: one JSON document per session."""
        return _cli_root(home, "AUGMENT_CACHE_DIR") / "sessions"

    def vscode_root(self, home: Path) -> Path:
        """VS Code workspace storage; the extension keeps a LevelDB in each workspace."""
        return _vscode_user_dir(home) / "workspaceStorage"

    def store_roots(self, home: Path) -> list[Path]:
        return [self.sessions_v2_root(home), self.legacy_root(home), self.vscode_root(home)]
