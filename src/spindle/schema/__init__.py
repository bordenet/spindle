"""SQLite schema. Migrations start when ingest does. Nothing is created in M0."""

SCHEMA_VERSION = 0


def connect(path: object) -> object:
    """Open the spindle database. Not implemented in M0."""
    del path
    raise NotImplementedError("not implemented in M0")
