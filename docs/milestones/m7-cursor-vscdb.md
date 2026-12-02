# M7: Cursor IDE `state.vscdb` ingest

**Correlation:** `spindle-m7-cursor-vscdb`
**Status:** done (merged `#28`, QA PASS + Local Mac proof on `4aa30f1`)
**Depends on:** M6 merged on `main`

## Goal

Ingest **Cursor IDE composer sessions** from the global
`state.vscdb` (`cursorDiskKV` keys `composerData:` / `bubbleId:`) into
spindle SQLite, in addition to the existing CLI agent-transcript JSONL
parser. Workspace-local `workspaceStorage/*/state.vscdb` enrichment
(cwd/branch) is optional when cheap; do not require it for acceptance.
Cloud-only / hosted Cursor chats with no local DB rows stay out of scope.

## Acceptance criteria

1. Synthetic home materialization builds a minimal SQLite `state.vscdb`
   under the Cursor adapter's global path (macOS/Linux layout via
   `--home`) with at least one `composerData:<id>` row and matching
   `bubbleId:<composerId>:<bubbleId>` rows (type `1` = human, type `2` =
   assistant) in `cursorDiskKV`. Do **not** commit a binary `.vscdb` under
   `tests/fixtures/` (generate at runtime in `synthetic_home`).
2. `uv run spindle ingest --home <synthetic> --agent cursor` exits 0 and
   writes ≥1 session whose `source_path` identifies the IDE composer
   (e.g. ends with `state.vscdb/<composerId>` or equivalent documented
   form), with human vs assistant turns from bubble `type` / `text`.
3. Existing CLI agent-transcript ingest still works on the same home
   (both sources may contribute sessions; session ids must not collide
   across IDE vs CLI for the same materialization).
4. Missing or empty `state.vscdb` is non-fatal (0 IDE sessions; CLI and
   other agents may still succeed). Corrupt / unreadable DB must not
   crash the whole ingest (skip IDE with a clear stderr line or 0
   sessions from that root).
5. Redaction still runs before persist. Re-ingest of the same composer
   session id is idempotent.
6. `doctor`, `score`, `propose`, `report`, and `run` still work on a
   synthetic home that includes IDE Cursor data. `show` / `measure`
   remain stubs; `apply` remains dry-run refuse.
7. `uv run ruff check .`, `uv run ruff format --check .`,
   `uv run mypy --strict src`, and `uv run pytest` pass.
8. **README stays current:** "What works today (M7)"; Cursor listed as
   CLI transcripts **and** IDE `state.vscdb` composer bubbles; layout
   honest. Update `docs/agents/cursor.md` to state M7 shipped the IDE
   parser and what remains out of scope (hosted-only chats, unverified
   tool-result fields beyond text bubbles).
9. Public `docs/cos/` stays free of private-repo references. Mark this
   packet done only after QA PASS + merge.

## Path claim (implementer)

Allowed: `src/spindle/adapters/cursor.py`, `src/spindle/adapters/parse.py`,
`src/spindle/adapters/parse_cursor.py` (and/or a sibling module),
`tests/**` including `synthetic_home.py`, `README.md`,
`docs/agents/cursor.md`, `docs/milestones/m7-cursor-vscdb.md`,
`docs/m0-status.md`, `docs/cos/operating.md` project section (queue state).

Forbidden: network calls; writing agent stores; committing real or large
binary `.vscdb` fixtures; `show`/`measure` bodies; swear words; private
repo links; reading Bubble fields beyond what is needed for role + text
(optional `toolResults` text may map to `tool` turns if present and
simple—do not invent a full tool schema).

## Evidence to return

- Branch, HEAD SHA, PR URL
- How the synthetic `state.vscdb` is built (function name / path)
- Gate exit codes
- Confirmation README is M7-accurate
