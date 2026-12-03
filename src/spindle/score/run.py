"""Score ingested sessions and persist findings in SQLite."""

from __future__ import annotations

import sqlite3
import sys
from collections import Counter, deque
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from spindle.ingest import spindle_db_path
from spindle.schema import connect
from spindle.score.detect import (
    RawFinding,
    detect_human_explicit,
    detect_tool_behavioral,
    instruction_keys,
    starts_new_task,
    user_prose,
)


@dataclass(frozen=True, slots=True)
class TurnRow:
    turn_id: str
    agent: str
    session_id: str
    seq: int
    role: str
    body: str
    tool_status: str | None
    poll_target: str | None


def _finding_id(turn_id: str, signal_kind: str) -> str:
    return f"{turn_id}:{signal_kind}"


def _load_turns(conn: sqlite3.Connection) -> dict[tuple[str, str], list[TurnRow]]:
    rows = conn.execute(
        """
        SELECT t.turn_id, agent, session_id, seq, role, body, o.status, o.poll_target
        FROM turns t LEFT JOIN tool_outcomes o ON t.turn_id = o.turn_id
        ORDER BY agent, session_id, seq
        """
    ).fetchall()
    by_session: dict[tuple[str, str], list[TurnRow]] = {}
    for turn_id, agent, session_id, seq, role, body, status, poll_target in rows:
        key = (agent, session_id)
        by_session.setdefault(key, []).append(
            TurnRow(
                turn_id=str(turn_id),
                agent=str(agent),
                session_id=str(session_id),
                seq=int(seq),
                role=str(role),
                body=str(body),
                tool_status=status,
                poll_target=poll_target,
            )
        )
    return by_session


def _polling_loops(turns: list[TurnRow]) -> list[tuple[TurnRow, RawFinding]]:
    counts: Counter[str] = Counter()
    findings: list[tuple[TurnRow, RawFinding]] = []
    for turn in turns:
        if turn.role == "human":
            counts.clear()
        target = turn.poll_target
        if turn.role != "tool" or target is None:
            continue
        if turn.tool_status != "pending":
            counts.pop(target, None)
            continue
        counts[target] += 1
        if counts[target] != 3:
            continue
        findings.append(
            (
                turn,
                RawFinding(
                    "behavioral.polling_loop",
                    "polling_loop",
                    "behavioral",
                    0,
                    turn.body[:120] or "Tool reported the job pending without output.",
                ),
            )
        )
    return findings


def _score_session(turns: list[TurnRow]) -> list[tuple[TurnRow, RawFinding]]:
    out: list[tuple[TurnRow, RawFinding]] = []
    attempts = 0
    recent: deque[tuple[int, int, set[str]]] = deque(maxlen=8)
    for turn in turns:
        if turn.role != "human":
            attempts += 1
            if turn.role == "tool":
                findings = detect_tool_behavioral(turn.body, status=turn.tool_status)
                out.extend((turn, finding) for finding in findings)
            continue

        prose = user_prose(turn.body)
        if starts_new_task(prose):
            recent.clear()
            attempts = 0
        keys = instruction_keys(prose)
        unmatched = keys.copy()
        repeated = None
        for earlier_attempts, earlier_seq, earlier_keys in reversed(recent):
            matches = unmatched & earlier_keys
            if earlier_attempts < attempts and matches:
                instruction = max(matches, key=lambda key: (len(key), key))
                repeated = f"Also requested at turn {earlier_seq} — {instruction}"
                break
            unmatched.difference_update(earlier_keys)
        recent.append((attempts, turn.seq, keys))
        findings = detect_human_explicit(
            prose, attempted=attempts > 0, repeated=repeated, has_instruction=bool(keys)
        )
        out.extend((turn, finding) for finding in findings)
    out.extend(_polling_loops(turns))
    return out


def _persist_findings(
    conn: sqlite3.Connection,
    findings: list[tuple[TurnRow, RawFinding]],
    scored_at: str,
) -> int:
    conn.execute("DELETE FROM score_findings")
    for turn, raw in findings:
        conn.execute(
            """
            INSERT INTO score_findings (
                finding_id, agent, session_id, turn_id,
                signal_class, signal_kind, category, weight, excerpt, scored_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                _finding_id(turn.turn_id, raw.signal_kind),
                turn.agent,
                turn.session_id,
                turn.turn_id,
                raw.signal_class,
                raw.signal_kind,
                raw.category,
                raw.weight,
                raw.excerpt,
                scored_at,
            ),
        )
    conn.commit()
    return len(findings)


def run_score(home: Path) -> int:
    """Score all sessions in the spindle database under *home*."""
    home_path = home
    db_path = spindle_db_path(home_path)
    if not db_path.is_file():
        print(f"spindle score: no database at {db_path} (run ingest first)", file=sys.stderr)
        return 1

    conn = connect(db_path)
    by_session = _load_turns(conn)
    if not by_session:
        print("spindle score: no ingested turns", file=sys.stderr)
        conn.close()
        return 1

    scored_at = datetime.now(UTC).replace(microsecond=0).isoformat()
    all_findings: list[tuple[TurnRow, RawFinding]] = []
    for turns in by_session.values():
        all_findings.extend(_score_session(turns))

    count = _persist_findings(conn, all_findings, scored_at)
    conn.close()
    print(f"spindle score: {count} finding(s) across {len(by_session)} session(s)", file=sys.stdout)
    return 0
