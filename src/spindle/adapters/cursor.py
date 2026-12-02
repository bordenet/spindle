"""Cursor IDE and CLI store locations (IDE vscdb + CLI agent-transcripts)."""

import os
import sys
from pathlib import Path


class CursorAdapter:
    name = "cursor"

    def store_roots(self, home: Path) -> list[Path]:
        user = _cursor_user_dir(home)
        cli_override = os.environ.get("CURSOR_CONFIG_DIR", "").strip()
        cli_home = Path(cli_override) if cli_override else home / ".cursor"
        return [
            user / "globalStorage" / "state.vscdb",
            user / "workspaceStorage",
            cli_home / "projects",
        ]


def _cursor_user_dir(home: Path) -> Path:
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "Cursor" / "User"
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA", "").strip()
        base = Path(appdata) if appdata else home / "AppData" / "Roaming"
        return base / "Cursor" / "User"
    xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
    if xdg:
        candidate = Path(xdg) / "Cursor" / "User"
        if candidate.is_dir():
            return candidate
    return home / ".config" / "Cursor" / "User"
