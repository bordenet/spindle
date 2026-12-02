# M1: Ingest

**Correlation:** `spindle-m1-ingest`
**Status:** implemented (see `cursor/m1-ingest-3e8b`)
**Depends on:** M0 on `main`

## Goal

Make `spindle ingest` read supported local session stores (via adapters),
redact secrets, and persist sessions and turns in a local SQLite database
under `~/.spindle` (or `--home`-relative `.spindle`). Agent stores stay
read-only.

## Acceptance criteria

1. `uv run spindle ingest --home <synthetic>` exits 0 and creates
   `<home>/.spindle/spindle.db` (or documented equivalent path).
2. SQLite has tables that separate **sessions** from **turns**, and turns
   record speaker/role so human text is distinct from tool and assistant text.
3. Synthetic fixtures under `tests/fixtures/` (or a test harness that maps
   them into a fake home) ingest for at least Claude Code and Codex; Cursor,
   Grok Build, and Amp either ingest or have an explicit skipped/documented
   adapter gap with a failing-safe message.
4. Redaction runs before persist. A fixture or unit test shows a fake API
   key / token pattern is not stored verbatim.
5. Re-running ingest is idempotent for the same session ids (no duplicate
   rows for unchanged sessions).
6. `spindle doctor` still works. Unimplemented commands still exit non-zero
   with a clear message (update the M0 string if needed to "not implemented").
7. `uv run ruff check .`, `uv run ruff format --check .`,
   `uv run mypy --strict src`, and `uv run pytest` pass.
8. README "What works today" reflects M1 honestly. `docs/m0-status.md` is
   updated or superseded so public checklist no longer claims private.

## Path claim (implementer)

Allowed: `src/spindle/**`, `tests/**`, `docs/milestones/m1-ingest.md`,
`docs/m0-status.md`, `README.md`, `pyproject.toml` only if a new runtime
dependency is required (prefer stdlib sqlite3).

Forbidden: vendoring cass/deja, network calls, writing into agent store
paths, implementing score/propose beyond leaving stubs.

## Evidence to return

- Branch name and HEAD SHA
- Commands run and exit codes
- Brief schema summary
- Notes on any agent left unimplemented
