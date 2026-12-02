"""Read-only one-shot rate from scored sessions."""

from __future__ import annotations

import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from spindle.ingest import spindle_db_path

_SINCE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DAY_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")
_HEADER = "one_shot_rate: session = one ingested session; corrective = signal_kind corrective_turn"
_UNDATED = "(undated)"
_UNKNOWN = "(unknown)"


@dataclass(frozen=True, slots=True)
class SessionRate:
    agent: str
    repo: str
    day: str
    one_shot: bool


def _rate(one_shot: int, total: int) -> str:
    if total == 0:
        return "n/a (0 sessions)"
    return f"{one_shot}/{total} ({one_shot / total:.3f})"


def _repo(cwd: str | None) -> str:
    if cwd is None or cwd.strip() == "":
        return _UNKNOWN
    return cwd


def _day(updated_at: str | None) -> str:
    if updated_at is None:
        return _UNDATED
    match = _DAY_RE.match(updated_at)
    if match is None:
        return _UNDATED
    return match.group(1)


def _one_shot_count(group: list[SessionRate]) -> int:
    return sum(1 for row in group if row.one_shot)


def _group_lines(sessions: list[SessionRate]) -> list[str]:
    lines = [f"overall: {_rate(_one_shot_count(sessions), len(sessions))}"]
    if not sessions:
        return lines
    by_agent: dict[str, list[SessionRate]] = {}
    by_repo: dict[str, list[SessionRate]] = {}
    by_day: dict[str, list[SessionRate]] = {}
    for row in sessions:
        by_agent.setdefault(row.agent, []).append(row)
        by_repo.setdefault(row.repo, []).append(row)
        by_day.setdefault(row.day, []).append(row)
    for label in sorted(by_agent):
        group = by_agent[label]
        lines.append(f"agent: {label}: {_rate(_one_shot_count(group), len(group))}")
    for label in sorted(by_repo):
        group = by_repo[label]
        lines.append(f"repo: {label}: {_rate(_one_shot_count(group), len(group))}")
    for label in sorted(by_day, key=lambda day: (day == _UNDATED, day)):
        group = by_day[label]
        lines.append(f"day: {label}: {_rate(_one_shot_count(group), len(group))}")
    return lines


def format_measure(sessions: list[SessionRate], since: str | None) -> str:
    """Render the sealed one-shot report for *sessions*."""
    lines = [_HEADER]
    if since is None:
        lines.extend(_group_lines(sessions))
    else:
        dated = [row for row in sessions if row.day != _UNDATED]
        undated = [row for row in sessions if row.day == _UNDATED]
        before = [row for row in dated if row.day < since]
        on_or_after = [row for row in dated if row.day >= since]
        lines.append(f"window: before {since}")
        lines.extend(_group_lines(before))
        lines.append(f"window: on_or_after {since}")
        lines.extend(_group_lines(on_or_after))
        if undated:
            lines.append(f"day: {_UNDATED}: {_rate(_one_shot_count(undated), len(undated))}")
    lines.append("")
    return "\n".join(lines)


def _load(conn: sqlite3.Connection) -> list[SessionRate]:
    corrective = {
        (str(agent), str(session_id))
        for agent, session_id in conn.execute(
            """
            SELECT DISTINCT agent, session_id
            FROM score_findings
            WHERE signal_kind = 'corrective_turn'
            """
        )
    }
    rows = conn.execute(
        """
        SELECT agent, session_id, cwd, updated_at
        FROM sessions
        ORDER BY agent, session_id
        """
    ).fetchall()
    loaded: list[SessionRate] = []
    for agent, session_id, cwd, updated_at in rows:
        key = (str(agent), str(session_id))
        loaded.append(
            SessionRate(
                agent=str(agent),
                repo=_repo(None if cwd is None else str(cwd)),
                day=_day(None if updated_at is None else str(updated_at)),
                one_shot=key not in corrective,
            )
        )
    return loaded


def run_measure(home: Path, since: str | None = None) -> int:
    """Print the one-shot rate for *home*. Read-only."""
    if since is not None and _SINCE_RE.fullmatch(since) is None:
        print("spindle measure: --since must be YYYY-MM-DD", file=sys.stderr)
        return 1
    db_path = spindle_db_path(home)
    if not db_path.is_file():
        print(
            f"spindle measure: no database at {db_path} (run ingest and score first)",
            file=sys.stderr,
        )
        return 1
    conn = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        sessions = _load(conn)
    finally:
        conn.close()
    sys.stdout.write(format_measure(sessions, since))
    return 0
