"""Optional reader of an index built by another tool.

Not used. See ADR-0001. This module exists so a later milestone can add a
reader without changing call sites that already go through ``Adapter``.
"""

from pathlib import Path


class IndexBackedAdapter:
    name = "index-backed"

    def store_roots(self, home: Path) -> list[Path]:
        del home
        return []
