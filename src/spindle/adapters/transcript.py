"""Shared helpers for building turns from agent transcripts."""

from __future__ import annotations

from spindle.types import Turn, TurnRole

_ERROR_PREFIX = "error: "


class TurnLog:
    """Ordered turns for one session. Blank bodies are dropped."""

    def __init__(self) -> None:
        self.items: list[Turn] = []

    def add(self, role: TurnRole, body: str) -> None:
        if body.strip():
            self.items.append(Turn(seq=len(self.items), role=role, body=body))

    def add_tool(self, body: str, *, failed: bool) -> None:
        """A tool result. One the agent marked failed gets an ``error:`` prefix."""
        if failed:
            body = _ERROR_PREFIX + (body.strip() or "tool call failed")
        self.add("tool", body)

    def has_human(self) -> bool:
        """False for a session nobody typed into; those are not counted."""
        return any(turn.role == "human" for turn in self.items)


def block_text(content: object, *kinds: str) -> str:
    """Join the text of a string, or of content blocks whose type is in *kinds*."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    wanted = kinds or ("text",)
    parts: list[str] = []
    for block in content:
        if isinstance(block, dict) and block.get("type") in wanted:
            text = block.get("text")
            if isinstance(text, str) and text:
                parts.append(text)
    return "\n".join(parts)
