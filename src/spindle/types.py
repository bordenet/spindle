"""Normalized session shapes produced by adapters."""

from dataclasses import dataclass
from typing import Literal

TurnRole = Literal["human", "tool", "assistant"]


@dataclass(frozen=True, slots=True)
class Turn:
    seq: int
    role: TurnRole
    body: str


@dataclass(frozen=True, slots=True)
class Session:
    agent: str
    session_id: str
    cwd: str | None
    source_path: str
    updated_at: str | None
    turns: tuple[Turn, ...]
