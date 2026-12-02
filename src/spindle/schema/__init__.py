"""SQLite schema for ingested sessions and turns."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_VERSION = 1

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
"""


def connect(path: Path | str) -> sqlite3.Connection:
    """Open or create the spindle database and apply migrations."""
    db = sqlite3.Connection(str(path))
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(_DDL)
    row = db.execute("SELECT value FROM schema_meta WHERE key = 'version'").fetchone()
    if row is None:
        db.execute(
            "INSERT INTO schema_meta (key, value) VALUES ('version', ?)",
            (str(SCHEMA_VERSION),),
        )
    else:
        stored = int(row[0])
        if stored != SCHEMA_VERSION:
            raise RuntimeError(f"unsupported schema version {stored}; expected {SCHEMA_VERSION}")
    return db
