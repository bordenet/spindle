"""Split scored sessions into tasks and persist them."""

from __future__ import annotations

import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from spindle.ingest import spindle_db_path
from spindle.schema import connect


@dataclass(frozen=True, slots=True)
class TurnRow:
    turn_id: str
    seq: int
    role: str


@dataclass(frozen=True, slots=True)
class TaskSpan:
    task_index: int
    start_seq: int
    end_seq: int


def _task_id(agent: str, session_id: str, task_index: int) -> str:
    return f"{agent}:{session_id}:task:{task_index}"


def _corrective_turn_ids(conn: sqlite3.Connection, agent: str, session_id: str) -> set[str]:
    rows = conn.execute(
        """
        SELECT turn_id
        FROM score_findings
        WHERE agent = ? AND session_id = ? AND signal_kind = 'corrective_turn'
        """,
        (agent, session_id),
    ).fetchall()
    return {str(turn_id) for (turn_id,) in rows}


def _load_turns(conn: sqlite3.Connection, agent: str, session_id: str) -> list[TurnRow]:
    rows = conn.execute(
        """
        SELECT turn_id, seq, role
        FROM turns
        WHERE agent = ? AND session_id = ?
        ORDER BY seq
        """,
        (agent, session_id),
    ).fetchall()
    return [
        TurnRow(turn_id=str(turn_id), seq=int(seq), role=str(role)) for turn_id, seq, role in rows
    ]


def segment_turns(turns: list[TurnRow], corrective: set[str]) -> list[TaskSpan]:
    """Apply the sealed M10 cut rule to an ordered turn list."""
    if not turns:
        return []
    spans: list[TaskSpan] = []
    task_index = 0
    start_seq = turns[0].seq
    saw_agent = False
    for turn in turns:
        new_task = turn.role == "human" and turn.turn_id not in corrective and saw_agent
        if new_task:
            prev = next(t for t in reversed(turns) if t.seq < turn.seq)
            spans.append(TaskSpan(task_index=task_index, start_seq=start_seq, end_seq=prev.seq))
            task_index += 1
            start_seq = turn.seq
            saw_agent = False
        if turn.role in {"assistant", "tool"}:
            saw_agent = True
    spans.append(TaskSpan(task_index=task_index, start_seq=start_seq, end_seq=turns[-1].seq))
    return spans


def _replace_session_tasks(
    conn: sqlite3.Connection,
    agent: str,
    session_id: str,
    spans: list[TaskSpan],
) -> None:
    conn.execute(
        "DELETE FROM tasks WHERE agent = ? AND session_id = ?",
        (agent, session_id),
    )
    for span in spans:
        conn.execute(
            """
            INSERT INTO tasks (
                task_id, agent, session_id, task_index, start_seq, end_seq
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                _task_id(agent, session_id, span.task_index),
                agent,
                session_id,
                span.task_index,
                span.start_seq,
                span.end_seq,
            ),
        )


def run_segment(home: Path) -> int:
    """Segment all sessions in *home*'s spindle database into tasks."""
    db_path = spindle_db_path(home)
    if not db_path.is_file():
        print(
            f"spindle segment: no database at {db_path} (run ingest and score first)",
            file=sys.stderr,
        )
        return 1
    conn = connect(db_path)
    try:
        sessions = conn.execute(
            "SELECT agent, session_id FROM sessions ORDER BY agent, session_id"
        ).fetchall()
        for agent_raw, session_raw in sessions:
            agent = str(agent_raw)
            session_id = str(session_raw)
            turns = _load_turns(conn, agent, session_id)
            corrective = _corrective_turn_ids(conn, agent, session_id)
            spans = segment_turns(turns, corrective)
            _replace_session_tasks(conn, agent, session_id, spans)
        conn.commit()
    finally:
        conn.close()
    return 0
