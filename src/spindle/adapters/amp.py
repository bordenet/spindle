"""Amp thread-store locations. M6 ingests legacy local JSON under threads/."""

import os
from pathlib import Path


class AmpAdapter:
    name = "amp"

    def store_roots(self, home: Path) -> list[Path]:
        xdg = os.environ.get("XDG_DATA_HOME", "").strip()
        data = Path(xdg) / "amp" if xdg else home / ".local" / "share" / "amp"
        return [data / "threads"]
