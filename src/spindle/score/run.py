"""Score ingested sessions and persist findings in SQLite."""

from __future__ import annotations

import sqlite3
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from spindle.ingest import spindle_db_path
from spindle.schema import connect
from spindle.score.detect import (
    RawFinding,
    detect_human_explicit,
    detect_tool_behavioral,
    is_corrective_human_turn,
)


@dataclass(frozen=True, slots=True)
class TurnRow:
    turn_id: str
    agent: str
    session_id: str
    seq: int
    role: str
    body: str


def _finding_id(turn_id: str, signal_kind: str) -> str:
    return f"{turn_id}:{signal_kind}"


def _load_turns(conn: sqlite3.Connection) -> dict[tuple[str, str], list[TurnRow]]:
    rows = conn.execute(
        """
        SELECT turn_id, agent, session_id, seq, role, body
        FROM turns
        ORDER BY agent, session_id, seq
        """
    ).fetchall()
    by_session: dict[tuple[str, str], list[TurnRow]] = {}
    for turn_id, agent, session_id, seq, role, body in rows:
        key = (agent, session_id)
        by_session.setdefault(key, []).append(
            TurnRow(
                turn_id=str(turn_id),
                agent=str(agent),
                session_id=str(session_id),
                seq=int(seq),
                role=str(role),
                body=str(body),
            )
        )
    return by_session


def _polling_loops(turns: list[TurnRow]) -> list[tuple[TurnRow, RawFinding]]:
    tool_bodies = [t for t in turns if t.role == "tool"]
    counts = Counter(t.body for t in tool_bodies)
    repeated = {body for body, n in counts.items() if n >= 2 and body.strip()}
    findings: list[tuple[TurnRow, RawFinding]] = []
    seen: set[str] = set()
    for turn in tool_bodies:
        if turn.body not in repeated or turn.body in seen:
            continue
        seen.add(turn.body)
        findings.append(
            (
                turn,
                RawFinding(
                    "behavioral.polling_loop",
                    "polling_loop",
                    "behavioral",
                    0,
                    turn.body[:120],
                ),
            )
        )
    return findings


def _score_session(turns: list[TurnRow]) -> list[tuple[TurnRow, RawFinding]]:
    out: list[tuple[TurnRow, RawFinding]] = []
    for idx, turn in enumerate(turns):
        if turn.role == "human":
            out.extend((turn, f) for f in detect_human_explicit(turn.body))
            prior = turns[idx - 1] if idx > 0 else None
            prior_attempt = prior is not None and prior.role in {"assistant", "tool"}
            corrective = is_corrective_human_turn(turn.body, prior_attempt)
            if corrective is not None:
                out.append((turn, corrective))
        elif turn.role == "tool":
            out.extend((turn, f) for f in detect_tool_behavioral(turn.body))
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
