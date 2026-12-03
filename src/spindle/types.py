"""Normalized session shapes produced by adapters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

TurnRole = Literal["human", "tool", "assistant"]
ToolStatus = Literal["success", "failure", "pending", "cancelled"]


@dataclass(frozen=True, slots=True)
class ToolResult:
    status: ToolStatus | None
    name: str | None = None
    exit_code: int | None = None
    poll_target: str | None = None

    @classmethod
    def from_fields(
        cls, *, is_error: object = None, exit_code: object = None, name: object = None
    ) -> ToolResult:
        code = exit_code if type(exit_code) is int and -(2**31) <= exit_code < 2**31 else None
        status: ToolStatus | None = None
        if is_error is True or code not in (None, 0):
            status = "failure"
        elif is_error is False or code == 0:
            status = "success"
        return cls(status, name if isinstance(name, str) and name else None, code)


@dataclass(frozen=True, slots=True)
class Turn:
    seq: int
    role: TurnRole
    body: str
    tool_result: ToolResult | None = None


@dataclass(frozen=True, slots=True)
class Session:
    agent: str
    session_id: str
    cwd: str | None
    source_path: str
    updated_at: str | None
    turns: tuple[Turn, ...]
