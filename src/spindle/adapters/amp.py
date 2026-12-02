"""Amp thread-store locations. Parsing is not implemented in M0.

The current Amp client keeps threads on ampcode.com. The path below is the
older local directory other readers still probe.
"""

import os
from pathlib import Path


class AmpAdapter:
    name = "amp"

    def store_roots(self, home: Path) -> list[Path]:
        xdg = os.environ.get("XDG_DATA_HOME", "").strip()
        data = Path(xdg) / "amp" if xdg else home / ".local" / "share" / "amp"
        return [data / "threads"]
