"""Normalize recorded Augment tool results without guessing from stdout."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from dataclasses import replace

from spindle.types import ToolResult, ToolStatus

_SHELL_RESULT = re.compile(
    r"\AHere are the results from executing the command\.\s*"
    r"<return-code>\s*(-?[0-9]{1,10})\s*</return-code>"
)
_BASH_FAILURE = re.compile(r"(?:\A|\n)Command exited with code (-?[0-9]{1,10})\s*\Z")
_TERMINAL_STATE = re.compile(
    r"\AHere is the output from terminal ([0-9]{1,20}) \(status: ([a-z]+)\):"
)
_JOB_STATES: dict[str, ToolStatus] = {
    "running": "pending",
    "pending": "pending",
    "queued": "pending",
    "completed": "success",
    "failed": "failure",
    "killed": "cancelled",
    "cancelled": "cancelled",
}


def tool_names(exchanges: Iterable[dict[str, object]]) -> dict[str, str]:
    """Map request/result IDs to their corresponding tool names in an exchange history."""
    names: dict[str, str] = {}
    for exchange in exchanges:
        nodes = exchange.get("response_nodes")
        if not isinstance(nodes, list):
            continue
        for node in nodes:
            call = node.get("tool_use") if isinstance(node, dict) else None
            if isinstance(call, dict):
                ident, name = call.get("tool_use_id"), call.get("tool_name")
                if isinstance(ident, str) and isinstance(name, str):
                    names[ident] = name
    return names


def augment_result(
    body: str, *, name: object, is_error: object, details: object = None
) -> ToolResult:
    """Read flags and the tool-specific result envelopes used by the Augment stores."""
    code = None
    if name == "launch-process":
        match = _SHELL_RESULT.match(body)
        if match:
            code = int(match[1])
    elif name == "bash" and is_error is True:
        match = _BASH_FAILURE.search(body)
        if match:
            code = int(match[1])
    outcome = ToolResult.from_fields(name=name, is_error=is_error, exit_code=code)

    status, target = None, None
    if name == "read-process":
        match = _TERMINAL_STATE.match(body)
        if match:
            status, target = _JOB_STATES.get(match[2]), f"terminal:{match[1]}"
    elif name == "get-subagent-result" and isinstance(details, dict):
        state, ident = details.get("status"), details.get("agentId")
        if isinstance(state, str) and isinstance(ident, str) and ident:
            status = _JOB_STATES.get(state.lower())
            target = "subagent:" + hashlib.sha256(ident.encode("utf-8", "replace")).hexdigest()
    if target is None:
        return outcome
    return replace(
        outcome,
        status=outcome.status if outcome.status == "failure" else status or outcome.status,
        poll_target=target,
    )
