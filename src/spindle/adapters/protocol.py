"""Adapter boundary. A new agent is a new module that satisfies this protocol."""

from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class Adapter(Protocol):
    """Read-only view of one agent's on-disk session store.

    M0 implements ``store_roots`` only. Parsing, normalization, and writes
    are later milestones.
    """

    name: str

    def store_roots(self, home: Path) -> list[Path]:
        """Paths this agent may write. Missing paths are normal."""
        ...
