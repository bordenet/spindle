"""Read-only check of which agent store paths exist."""

from pathlib import Path

from spindle.adapters import Adapter, agent_adapters

_INGESTION_NOTE = "native adapters; index-backed is not used (ADR-0001)"


def check_lines(home: Path, adapters: list[Adapter] | None = None) -> list[str]:
    """Return doctor lines. Does not create directories or open session files."""
    chosen = agent_adapters() if adapters is None else adapters
    lines = [f"home\t{home}"]
    for adapter in chosen:
        for root in adapter.store_roots(home):
            status = "found" if root.exists() else "missing"
            lines.append(f"{adapter.name}\t{status}\t{root}")
    lines.append(f"ingestion\t{_INGESTION_NOTE}")
    return lines


def render(home: Path) -> str:
    return "\n".join(check_lines(home)) + "\n"
