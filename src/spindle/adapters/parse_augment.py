"""Augment ingest: Auggie CLI sessions plus VS Code extension conversations."""

from __future__ import annotations

from pathlib import Path

from spindle.adapters.parse_augment_cli import parse_augment_cli
from spindle.adapters.parse_augment_vscode import parse_augment_vscode
from spindle.types import Session


def parse_augment(home: Path) -> list[Session]:
    """One session per id. A CLI session replaces an editor one with the same id."""
    found = {session.session_id: session for session in parse_augment_vscode(home)}
    found.update({session.session_id: session for session in parse_augment_cli(home)})
    return list(found.values())
