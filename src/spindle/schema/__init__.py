"""SQLite schema for ingested sessions, turns, findings, outcomes, and tasks."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_VERSION = 4


_DDL = """
CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    agent TEXT NOT NULL,
    session_id TEXT NOT NULL,
    cwd TEXT,
    source_path TEXT NOT NULL,
    updated_at TEXT,
  PRIMARY KEY (agent, session_id)
);

CREATE TABLE IF NOT EXISTS turns (
    agent TEXT NOT NULL,
    session_id TEXT NOT NULL,
    turn_id TEXT NOT NULL,
    seq INTEGER NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('human', 'tool', 'assistant')),
    body TEXT NOT NULL,
    PRIMARY KEY (turn_id),
    FOREIGN KEY (agent, session_id) REFERENCES sessions (agent, session_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS score_findings (
    finding_id TEXT PRIMARY KEY,
    agent TEXT NOT NULL,
    session_id TEXT NOT NULL,
    turn_id TEXT NOT NULL,
    signal_class TEXT NOT NULL,
    signal_kind TEXT NOT NULL,
    category TEXT NOT NULL CHECK (
        category IN ('explicit', 'behavioral', 'outcome', 'corrective')
    ),
    weight INTEGER NOT NULL,
    excerpt TEXT NOT NULL,
    scored_at TEXT NOT NULL,
    FOREIGN KEY (turn_id) REFERENCES turns (turn_id) ON DELETE CASCADE,
    FOREIGN KEY (agent, session_id) REFERENCES sessions (agent, session_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tool_outcomes (
    turn_id TEXT PRIMARY KEY REFERENCES turns (turn_id) ON DELETE CASCADE,
    status TEXT CHECK (status IN ('success', 'failure', 'pending', 'cancelled')),
    name TEXT,
    exit_code INTEGER,
    poll_target TEXT
);

CREATE TABLE IF NOT EXISTS tasks (
    task_id TEXT PRIMARY KEY,
    agent TEXT NOT NULL,
    session_id TEXT NOT NULL,
    task_index INTEGER NOT NULL,
    start_seq INTEGER NOT NULL,
    end_seq INTEGER NOT NULL,
    FOREIGN KEY (agent, session_id) REFERENCES sessions (agent, session_id)
        ON DELETE CASCADE,
    UNIQUE (agent, session_id, task_index)
);

CREATE INDEX IF NOT EXISTS idx_score_findings_session
    ON score_findings (agent, session_id);

CREATE INDEX IF NOT EXISTS idx_score_findings_turn
    ON score_findings (turn_id);

CREATE INDEX IF NOT EXISTS idx_turns_session
    ON turns (agent, session_id);

CREATE INDEX IF NOT EXISTS idx_tasks_session
    ON tasks (agent, session_id);
"""


def _migrate(db: sqlite3.Connection, stored: int) -> None:
    if stored == SCHEMA_VERSION:
        return
    if stored in (1, 2, 3):
        # _DDL CREATE IF NOT EXISTS adds tool_outcomes / tasks without rewriting
        # existing turns or findings.
        db.execute(
            "UPDATE schema_meta SET value = ? WHERE key = 'version'",
            (str(SCHEMA_VERSION),),
        )
        db.commit()
        return
    raise RuntimeError(f"unsupported schema version {stored}; expected {SCHEMA_VERSION}")


def connect(path: Path | str) -> sqlite3.Connection:
    """Open or create the spindle database and apply migrations."""
    db = sqlite3.Connection(str(path))
    db.execute("PRAGMA foreign_keys = ON")
    # Overwrite deleted content, so a turn re-redacted later leaves no old copy.
    db.execute("PRAGMA secure_delete = ON")
    db.executescript(_DDL)
    row = db.execute("SELECT value FROM schema_meta WHERE key = 'version'").fetchone()
    if row is None:
        db.execute(
            "INSERT INTO schema_meta (key, value) VALUES ('version', ?)",
            (str(SCHEMA_VERSION),),
        )
        db.commit()
    else:
        stored = int(row[0])
        _migrate(db, stored)
    return db
