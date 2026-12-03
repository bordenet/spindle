"""Read agent stores, redact, and persist to spindle SQLite."""

from __future__ import annotations

import sqlite3
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from spindle.adapters import agent_adapters
from spindle.adapters.protocol import Adapter
from spindle.redact import redact
from spindle.schema import connect
from spindle.types import Session, Turn

_AGENT_BY_NAME = {a.name: a for a in agent_adapters()}

# Raise when parsing or redaction changes what an existing row should hold.
PARSER_VERSION = "2"


def spindle_db_path(home: Path) -> Path:
    return home / ".spindle" / "spindle.db"


def parse_since(value: str | None) -> datetime | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    return _aware(datetime.fromisoformat(cleaned.replace("Z", "+00:00")))


def _aware(value: datetime) -> datetime:
    """Read a timestamp without an offset as UTC so every pair compares."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _turn_id(agent: str, session_id: str, seq: int) -> str:
    return f"{agent}:{session_id}:{seq}"


def _session_updated(session: Session) -> datetime | None:
    if session.updated_at:
        try:
            return _aware(datetime.fromisoformat(session.updated_at.replace("Z", "+00:00")))
        except ValueError:
            return None
    return None


def _filter_since(sessions: list[Session], since: datetime | None) -> list[Session]:
    if since is None:
        return sessions
    out: list[Session] = []
    for session in sessions:
        updated = _session_updated(session)
        if updated is None or updated >= since:
            out.append(session)
    return out


def _encodable(text: str) -> str:
    """Replace lone surrogates, which JSON allows and SQLite cannot store."""
    return text.encode("utf-8", "replace").decode("utf-8")


def _redact_turn(turn: Turn) -> Turn:
    result = turn.tool_result
    if result and result.name is not None:
        result = replace(result, name=redact(_encodable(result.name)))
    return replace(turn, body=redact(_encodable(turn.body)), tool_result=result)


def _redact_session(session: Session) -> Session:
    return Session(
        agent=session.agent,
        session_id=_encodable(session.session_id),
        cwd=None if session.cwd is None else redact(_encodable(session.cwd)),
        source_path=_encodable(session.source_path),
        updated_at=None if session.updated_at is None else _encodable(session.updated_at),
        turns=tuple(_redact_turn(turn) for turn in session.turns),
    )


def persist_sessions(conn: sqlite3.Connection, sessions: list[Session]) -> int:
    """Upsert sessions and replace turns. Returns number of sessions written."""
    written = 0
    for session in sessions:
        redacted = _redact_session(session)
        conn.execute(
            """
            INSERT INTO sessions (agent, session_id, cwd, source_path, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (agent, session_id) DO UPDATE SET
                cwd = excluded.cwd,
                source_path = excluded.source_path,
                updated_at = excluded.updated_at
            """,
            (
                redacted.agent,
                redacted.session_id,
                redacted.cwd,
                redacted.source_path,
                redacted.updated_at,
            ),
        )
        conn.execute(
            "DELETE FROM turns WHERE agent = ? AND session_id = ?",
            (redacted.agent, redacted.session_id),
        )
        for turn in redacted.turns:
            turn_id = _turn_id(redacted.agent, redacted.session_id, turn.seq)
            conn.execute(
                """
                INSERT INTO turns (agent, session_id, turn_id, seq, role, body)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    redacted.agent,
                    redacted.session_id,
                    turn_id,
                    turn.seq,
                    turn.role,
                    turn.body,
                ),
            )
            result = turn.tool_result
            if turn.role == "tool" and result is not None:
                conn.execute(
                    """INSERT INTO tool_outcomes (turn_id, status, name, exit_code, poll_target)
                    VALUES (?, ?, ?, ?, ?)""",
                    (turn_id, result.status, result.name, result.exit_code, result.poll_target),
                )
        written += 1
    conn.commit()
    return written


def _check_parser_version(conn: sqlite3.Connection, db_path: Path) -> None:
    """Warn while the database holds rows an earlier version wrote. Deletes nothing."""
    row = conn.execute("SELECT value FROM schema_meta WHERE key = 'parser_version'").fetchone()
    if row is not None and row[0] == PARSER_VERSION:
        return
    if conn.execute("SELECT 1 FROM sessions LIMIT 1").fetchone() is None:
        conn.execute(
            "INSERT OR REPLACE INTO schema_meta (key, value) VALUES ('parser_version', ?)",
            (PARSER_VERSION,),
        )
        conn.commit()
        return
    print(
        f"spindle ingest: warning: {db_path} has rows from an earlier version. They can "
        "include sessions that are now skipped, with weaker redaction. To rebuild, remove "
        "that file and run again; sessions whose source files are gone will not return.",
        file=sys.stderr,
    )


def ingest_adapter(adapter: Adapter, home: Path) -> tuple[list[Session], str | None]:
    """Return parsed sessions and an optional skip reason."""
    from spindle.adapters import parse as adapter_parse

    parser = adapter_parse.parser_for(adapter.name)
    if parser is None:
        return [], f"{adapter.name}: ingest not implemented yet (no parser)"
    return parser(home), None


def run_ingest(
    home: Path,
    agents: list[str] | None = None,
    since: str | None = None,
) -> int:
    """Ingest selected agents from *home* into *home*/.spindle/spindle.db."""
    names = agents if agents else list(_AGENT_BY_NAME)
    unknown = [name for name in names if name not in _AGENT_BY_NAME]
    if unknown:
        print(f"spindle ingest: unknown agent(s): {', '.join(unknown)}", file=sys.stderr)
        return 2

    since_dt = parse_since(since)
    db_path = spindle_db_path(home)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(db_path)
    _check_parser_version(conn, db_path)

    total_sessions = 0
    any_parsed = False
    for name in names:
        adapter = _AGENT_BY_NAME[name]
        sessions, skip = ingest_adapter(adapter, home)
        if skip:
            print(f"spindle ingest: {skip}", file=sys.stderr)
            continue
        any_parsed = True
        filtered = _filter_since(sessions, since_dt)
        total_sessions += persist_sessions(conn, filtered)
        print(
            f"spindle ingest: {name}: {len(filtered)} session(s) from {len(sessions)} found",
            file=sys.stdout,
        )

    conn.close()
    if total_sessions == 0 and not any_parsed:
        return 1
    return 0
