"""Agent adapters. Native adapters are the ingestion path; see ADR-0001."""

from spindle.adapters.amp import AmpAdapter
from spindle.adapters.augment import AugmentAdapter
from spindle.adapters.claude_code import ClaudeCodeAdapter
from spindle.adapters.codex import CodexAdapter
from spindle.adapters.cursor import CursorAdapter
from spindle.adapters.grok_build import GrokBuildAdapter
from spindle.adapters.index_backed import IndexBackedAdapter
from spindle.adapters.protocol import Adapter

__all__ = [
    "Adapter",
    "AmpAdapter",
    "AugmentAdapter",
    "ClaudeCodeAdapter",
    "CodexAdapter",
    "CursorAdapter",
    "GrokBuildAdapter",
    "IndexBackedAdapter",
    "agent_adapters",
]


def agent_adapters() -> list[Adapter]:
    """Adapters ``spindle doctor`` checks, in report order."""
    return [
        ClaudeCodeAdapter(),
        CodexAdapter(),
        CursorAdapter(),
        GrokBuildAdapter(),
        AmpAdapter(),
        AugmentAdapter(),
    ]
