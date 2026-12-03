"""Read-only one-shot rate from segmented tasks."""

from __future__ import annotations

import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from spindle.ingest import spindle_db_path
from spindle.schema import connect

_SINCE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DAY_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")
_HEADER = (
    "one_shot_rate: task = segmented task within a session; "
    "corrective = signal_kind corrective_turn"
)
_UNDATED = "(undated)"
_UNKNOWN = "(unknown)"


@dataclass(frozen=True, slots=True)
class TaskRate:
    agent: str
    repo: str
    day: str
    one_shot: bool


def _rate(one_shot: int, total: int) -> str:
    if total == 0:
        return "n/a (0 tasks)"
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


def _one_shot_count(group: list[TaskRate]) -> int:
    return sum(1 for row in group if row.one_shot)


def _group_lines(tasks: list[TaskRate]) -> list[str]:
    lines = [f"overall: {_rate(_one_shot_count(tasks), len(tasks))}"]
    if not tasks:
        return lines
    by_agent: dict[str, list[TaskRate]] = {}
    by_repo: dict[str, list[TaskRate]] = {}
    by_day: dict[str, list[TaskRate]] = {}
    for row in tasks:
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


def format_measure(tasks: list[TaskRate], since: str | None) -> str:
    """Render the sealed one-shot report for *tasks*."""
    lines = [_HEADER]
    if since is None:
        lines.extend(_group_lines(tasks))
    else:
        dated = [row for row in tasks if row.day != _UNDATED]
        undated = [row for row in tasks if row.day == _UNDATED]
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


def _load(conn: sqlite3.Connection) -> list[TaskRate]:
    corrective_turns = {
        (str(agent), str(session_id), str(turn_id))
        for agent, session_id, turn_id in conn.execute(
            """
            SELECT agent, session_id, turn_id
            FROM score_findings
            WHERE signal_kind = 'corrective_turn'
            """
        )
    }
    turn_seqs = {
        (str(agent), str(session_id), str(turn_id)): int(seq)
        for agent, session_id, turn_id, seq in conn.execute(
            "SELECT agent, session_id, turn_id, seq FROM turns"
        )
    }
    rows = conn.execute(
        """
        SELECT t.agent, t.session_id, t.start_seq, t.end_seq, s.cwd, s.updated_at
        FROM tasks AS t
        JOIN sessions AS s
          ON s.agent = t.agent AND s.session_id = t.session_id
        ORDER BY t.agent, t.session_id, t.task_index
        """
    ).fetchall()
    loaded: list[TaskRate] = []
    for agent, session_id, start_seq, end_seq, cwd, updated_at in rows:
        agent_s = str(agent)
        session_s = str(session_id)
        start = int(start_seq)
        end = int(end_seq)
        has_corrective = False
        for (a, sid, turn_id), seq in turn_seqs.items():
            if a != agent_s or sid != session_s:
                continue
            if start <= seq <= end and (a, sid, turn_id) in corrective_turns:
                has_corrective = True
                break
        loaded.append(
            TaskRate(
                agent=agent_s,
                repo=_repo(None if cwd is None else str(cwd)),
                day=_day(None if updated_at is None else str(updated_at)),
                one_shot=not has_corrective,
            )
        )
    return loaded


def run_measure(home: Path, since: str | None = None) -> int:
    """Print the task one-shot rate for *home*. Read-only."""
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
    conn = connect(db_path)
    try:
        tasks = _load(conn)
    finally:
        conn.close()
    sys.stdout.write(format_measure(tasks, since))
    return 0
