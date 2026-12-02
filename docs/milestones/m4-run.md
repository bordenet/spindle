# M4: Run

**Correlation:** `spindle-m4-run`
**Status:** done (merged `#19`, QA PASS on `e57d5bd`)
**Depends on:** M3 merged on `main`

## Goal

Make `spindle run` the offline nightly entry point: orchestrate
`ingest → score → propose` against one `--home` without writing agent
stores. `report` stays stubbed; `run` must not pretend a report was written.

## Acceptance criteria

1. `uv run spindle run --home <synthetic>` exits 0 after a synthetic home is
   materialized (Claude Code / Codex / Cursor / Grok fixtures as today).
2. `run` invokes ingest, then score, then propose in that order against the
   same `--home`. After a successful run, `<home>/.spindle/spindle.db` has
   sessions/turns/`score_findings`, and `<home>/.spindle/proposals/` has at
   least one proposal when evidence meets the default min-evidence bar.
3. `run` accepts `--home`, optional repeated `--agent` (same choices as
   ingest), optional `--since`, and `--min-evidence` (passed through to
   propose; default 2).
4. If ingest, score, or propose returns non-zero, `run` stops and returns
   that non-zero code (no later steps). Amp's documented ingest skip remains
   an ingest-internal message and must not by itself fail `run` when other
   agents ingested successfully (same behavior as `spindle ingest` today).
5. `run` prints a clear stderr or stdout note that `report` is not part of
   this milestone (skipped / not implemented). It must not create a fake
   report file.
6. Re-running `run` on the same synthetic home is idempotent for session ids,
   finding counts for unchanged inputs, and proposal ids (no duplicate clutter).
7. `doctor`, `ingest`, `score`, and `propose` still work; `report`, `show`,
   and `measure` remain stubs exiting non-zero with a clear message.
   `apply` remains dry-run refuse.
8. `uv run ruff check .`, `uv run ruff format --check .`,
   `uv run mypy --strict src`, and `uv run pytest` pass. README "What works
   today" reflects M4 honestly. Mark this packet done only after QA PASS and
   merge. Public `docs/cos/` stays free of private-repo references.

## Path claim (implementer)

Allowed: `src/spindle/cli.py`, `src/spindle/run/**` (new) if helpful,
`tests/**`, `README.md`, `docs/milestones/m4-run.md`, `docs/m0-status.md`,
`docs/cos/operating.md` project section only for queue state.

Forbidden: implementing `report`/`show`/`measure` bodies beyond stubs;
writing agent stores; network; vendoring cass/deja; spelling real swear
words; linking private repos; launchd plists.

## Evidence to return

- Branch name, HEAD SHA, PR URL
- Commands run and exit codes
- How `--agent` / `--since` / `--min-evidence` are threaded
- Confirmation that no report artifact is written
