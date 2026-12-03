"""Shared helpers for reading agent transcripts and building turns."""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from spindle.adapters.augment_tools import augment_result
from spindle.types import ToolResult, Turn, TurnRole

# Preserve the visible prefix on tool failures for transcript review.
ERROR_PREFIX = "error: "

_SKILL_OPEN = "<skill name="
_SKILL_CLOSE = re.compile(r"^</skill>[ \t]*\r?$", re.MULTILINE)
_PERCENT = re.compile(rb"%([0-9A-Fa-f]{2})")


def warn(agent: str, message: str) -> None:
    """Tell the user that something could not be read."""
    print(f"spindle ingest: {agent}: {message}", file=sys.stderr)


def report_skips(agent: str, skipped: Mapping[str, int]) -> None:
    """Say how many sessions were left out, so a format change does not go unseen."""
    parts = [f"{count} {reason}" for reason, count in skipped.items() if count]
    if parts:
        warn(agent, "skipped " + ", ".join(parts))


def file_uri_path(uri: object) -> str | None:
    """The path of a ``file://`` URI, percent-decoded."""
    if not isinstance(uri, str) or not uri.startswith("file://"):
        return None
    raw = uri[len("file://") :].encode("utf-8", "replace")
    path = _PERCENT.sub(lambda match: bytes([int(match.group(1), 16)]), raw).decode(
        "utf-8", "replace"
    )
    if not path:
        return None
    if not path.startswith("/"):
        return "/" + path
    # file:///C:/work on Windows
    if len(path) >= 3 and path[2] == ":" and path[1].isalpha():
        return path[1:]
    return path


def jsonl_rows(path: Path, agent: str) -> list[dict[str, Any]]:
    """Object rows of a JSONL file. Unreadable files and bad lines are reported.

    Rows are split on newlines only: JSON strings may hold U+2028 and friends.
    A final line without a newline is a row still being written, and is quiet.
    """
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").split("\n")
    except OSError as error:
        warn(agent, f"cannot read {path}: {error.strerror or error}")
        return []
    rows: list[dict[str, Any]] = []
    bad = 0
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except (ValueError, RecursionError):
            bad += number < len(lines)
            continue
        if isinstance(row, dict):
            rows.append(row)
    if bad:
        warn(agent, f"skipped {bad} undecodable line(s) in {path}")
    return rows


class TurnLog:
    """Ordered turns for one session. Blank bodies are dropped."""

    def __init__(self) -> None:
        self.items: list[Turn] = []

    def add(self, role: TurnRole, body: str) -> None:
        if body.strip():
            self.items.append(Turn(seq=len(self.items), role=role, body=body))

    def add_tool(self, body: str, *, failed: bool | None, result: ToolResult | None = None) -> None:
        """A tool result. One the agent marked failed gets an ``error:`` prefix."""
        if failed:
            body = ERROR_PREFIX + (body.strip() or "tool call failed")
        outcome = result or ToolResult.from_fields(is_error=failed)
        if (
            body.strip()
            or outcome.status in ("failure", "pending", "cancelled")
            or outcome.poll_target
        ):
            self.items.append(Turn(len(self.items), "tool", body if body.strip() else "", outcome))

    def add_exchange(
        self,
        tool_results: Iterable[dict[str, Any]],
        request: object,
        response: object,
        tool_names: Mapping[str, str],
    ) -> None:
        """One Augment exchange.

        Tool results answer the previous exchange, so they precede new human text.
        """
        for result in tool_results:
            content = result.get("content")
            body = content if isinstance(content, str) else ""
            call_id, is_error = result.get("tool_use_id"), result.get("is_error")
            name = tool_names.get(call_id) if isinstance(call_id, str) else None
            self.add_tool(
                body,
                failed=is_error is True,
                result=augment_result(body, name=name, is_error=is_error),
            )
        if isinstance(request, str):
            self.add("human", strip_skill(request))
        if isinstance(response, str):
            self.add("assistant", response)

    def has_human(self) -> bool:
        """False for a session nobody typed into; those are not counted."""
        return any(turn.role == "human" for turn in self.items)


def tool_result_nodes(nodes: object) -> list[dict[str, Any]]:
    """The tool results among an Augment exchange's ``request_nodes``."""
    if not isinstance(nodes, list):
        return []
    results = (node.get("tool_result_node") for node in nodes if isinstance(node, dict))
    return [result for result in results if isinstance(result, dict)]


def strip_skill(text: str) -> str:
    """Drop leading expanded skill bodies, keeping what the human typed after them.

    A body ends at the first ``</skill>`` that stands on its own line.
    """
    while text.lstrip().startswith(_SKILL_OPEN):
        close = _SKILL_CLOSE.search(text)
        if close is None:
            return ""
        text = text[close.end() :].strip()
    return text


def block_text(content: object, *kinds: str, fallback_to_content: bool = False) -> str:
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
            if fallback_to_content and not text:
                text = block.get("content")
            if isinstance(text, str) and text:
                parts.append(text)
    return "\n".join(parts)
