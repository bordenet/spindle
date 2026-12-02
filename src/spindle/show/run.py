"""Print one score finding and cited turn context (read-only)."""

from __future__ import annotations

import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from spindle.ingest import spindle_db_path
from spindle.schema import connect

_BODY_TRUNCATE = 500


@dataclass(frozen=True, slots=True)
class FindingRow:
    finding_id: str
    agent: str
    session_id: str
    turn_id: str
    signal_class: str
    signal_kind: str
    category: str
    weight: int
    excerpt: str
    scored_at: str


@dataclass(frozen=True, slots=True)
class TurnContext:
    turn_id: str
    role: str
    body: str
    seq: int


def _truncate(text: str, limit: int = _BODY_TRUNCATE) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def _load_finding(conn: sqlite3.Connection, finding_id: str) -> FindingRow | None:
    row = conn.execute(
        """
        SELECT finding_id, agent, session_id, turn_id, signal_class, signal_kind,
               category, weight, excerpt, scored_at
        FROM score_findings
        WHERE finding_id = ?
        """,
        (finding_id,),
    ).fetchone()
    if row is None:
        return None
    return FindingRow(
        finding_id=str(row[0]),
        agent=str(row[1]),
        session_id=str(row[2]),
        turn_id=str(row[3]),
        signal_class=str(row[4]),
        signal_kind=str(row[5]),
        category=str(row[6]),
        weight=int(row[7]),
        excerpt=str(row[8]),
        scored_at=str(row[9]),
    )


def _load_turn(conn: sqlite3.Connection, turn_id: str) -> TurnContext | None:
    row = conn.execute(
        "SELECT turn_id, role, body, seq FROM turns WHERE turn_id = ?",
        (turn_id,),
    ).fetchone()
    if row is None:
        return None
    return TurnContext(
        turn_id=str(row[0]),
        role=str(row[1]),
        body=str(row[2]),
        seq=int(row[3]),
    )


def _neighbor_turns(
    conn: sqlite3.Connection, *, agent: str, session_id: str, seq: int
) -> list[TurnContext]:
    rows = conn.execute(
        """
        SELECT turn_id, role, body, seq
        FROM turns
        WHERE agent = ? AND session_id = ? AND seq IN (?, ?)
        ORDER BY seq
        """,
        (agent, session_id, seq - 1, seq + 1),
    ).fetchall()
    return [
        TurnContext(turn_id=str(r[0]), role=str(r[1]), body=str(r[2]), seq=int(r[3])) for r in rows
    ]


def format_show(
    finding: FindingRow,
    cited: TurnContext | None,
    neighbors: list[TurnContext],
) -> str:
    lines = [
        f"finding_id: {finding.finding_id}",
        f"signal_kind: {finding.signal_kind}",
        f"category: {finding.category}",
        f"signal_class: {finding.signal_class}",
        f"agent: {finding.agent}",
        f"session_id: {finding.session_id}",
        f"turn_id: {finding.turn_id}",
        f"weight: {finding.weight}",
        f"excerpt: {finding.excerpt}",
        f"scored_at: {finding.scored_at}",
        "",
        "cited_turn:",
    ]
    if cited is None:
        lines.append("  (turn row missing in database)")
    else:
        lines.append(f"  role: {cited.role}")
        lines.append(f"  body: {_truncate(cited.body)}")
    if neighbors:
        lines.append("")
        lines.append("neighbor_turns:")
        for turn in neighbors:
            lines.append(f"  seq {turn.seq} ({turn.role}): {_truncate(turn.body, 200)}")
    lines.append("")
    return "\n".join(lines)


def run_show(home: Path, finding_id: str) -> int:
    """Look up *finding_id* in *home*'s spindle database and print to stdout."""
    db_path = spindle_db_path(home)
    if not db_path.is_file():
        print(
            f"spindle show: no database at {db_path} (run ingest and score first)",
            file=sys.stderr,
        )
        return 1

    conn = connect(db_path)
    try:
        finding = _load_finding(conn, finding_id)
        if finding is None:
            print(
                f"spindle show: unknown finding_id {finding_id!r}",
                file=sys.stderr,
            )
            return 1
        cited = _load_turn(conn, finding.turn_id)
        neighbors: list[TurnContext] = []
        if cited is not None:
            neighbors = _neighbor_turns(
                conn,
                agent=finding.agent,
                session_id=finding.session_id,
                seq=cited.seq,
            )
        text = format_show(finding, cited, neighbors)
    finally:
        conn.close()

    sys.stdout.write(text)
    return 0
