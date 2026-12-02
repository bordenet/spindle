# M6: Amp legacy ingest

**Correlation:** `spindle-m6-amp-ingest`
**Status:** done (merged `#25`, QA PASS on `1526a6c`)
**Depends on:** M5 merged on `main`

## Goal

Ingest **legacy on-disk Amp threads** from
`$XDG_DATA_HOME/amp/threads` or `~/.local/share/amp/threads` into spindle
SQLite via a native parser. Hosted ampcode.com threads stay out of scope
(no network, no `amp threads export`). Document that limit in README and
`docs/agents/amp.md`.

## Acceptance criteria

1. Synthetic home materialization places at least one Amp thread JSON under
   the Amp adapter's `store_roots` path (same layout deja-vu/cass expect:
   one file per thread with `id`, numeric `created`, and `messages[]`).
2. `uv run spindle ingest --home <synthetic> --agent amp` exits 0 and
   writes ≥1 session / turns into `<home>/.spindle/spindle.db` with roles
   that separate human vs assistant/tool as the message roles allow.
3. `uv run spindle ingest --home <synthetic>` (all agents) no longer prints
   `amp: ingest not implemented yet (no parser)`; Amp either contributes
   sessions or a **documented empty-store** message (not "no parser").
4. Redaction still runs before persist (existing pipeline). Re-ingest of the
   same Amp session id is idempotent.
5. Missing Amp threads directory remains non-fatal (0 sessions from Amp,
   overall ingest can still succeed via other agents).
6. `doctor`, `score`, `propose`, `report`, and `run` still work on a
   synthetic home that includes Amp. `show` / `measure` remain stubs;
   `apply` remains dry-run refuse.
7. `uv run ruff check .`, `uv run ruff format --check .`,
   `uv run mypy --strict src`, and `uv run pytest` pass.
8. **README stays current:** "What works today (M6)"; Amp listed as legacy
   local-thread ingest with hosted-threads out of scope; layout/docs links
   honest. Update `docs/agents/amp.md` to state M6 shipped the local
   parser and what remains out of scope.
9. Public `docs/cos/` stays free of private-repo references. Mark this
   packet done only after QA PASS + merge.

## Path claim (implementer)

Allowed: `src/spindle/adapters/amp.py`, `src/spindle/adapters/parse.py`
(and/or `parse_amp.py`), `tests/**` including `synthetic_home.py` and
fixtures, `README.md`, `docs/agents/amp.md`, `docs/milestones/m6-amp-ingest.md`,
`docs/m0-status.md`, `docs/cos/operating.md` project section (queue state).

Forbidden: network calls; invoking `amp` CLI; writing agent stores;
`show`/`measure` bodies; swear words; private repo links.

## Evidence to return

- Branch, HEAD SHA, PR URL
- Amp fixture / materialize path used
- Gate exit codes
- Confirmation README is M6-accurate
