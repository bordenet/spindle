# Cursor

**M7 shipped:** spindle ingests **CLI agent-transcripts** (JSONL under
`~/.cursor/projects/.../agent-transcripts/`) and **IDE composer sessions** from
the global `state.vscdb` (`cursorDiskKV` keys `composerData:<id>` and
`bubbleId:<composerId>:<bubbleId>`). Bubble `type` 1 maps to human turns, type 2
to assistant turns; simple `toolResults` text maps to tool turns when present.
Session ids are the transcript filename (CLI) or `composerId` (IDE).
`source_path` for IDE sessions ends with `state.vscdb/<composerId>`.

**Out of scope:** hosted-only Cursor chats with no local database rows; a full
tool-call schema beyond text / simple `toolResults`; workspace
`workspaceStorage/*/state.vscdb` enrichment unless added in a later milestone.

Not yet observed on the owner's machine for live IDE proof. Verify paths in M1
with `spindle doctor`. There is no access to that Mac from this VM.

## Sessions

**Documented (product rules, not the chat database).** Cursor's own docs
describe rules and `AGENTS.md`. They do not, on the pages cited below,
specify the SQLite key layout or the agent-transcript path. Those two
layouts are from other readers and from the owner's report, and they are
labeled that way.

**Reported by owner.** Cursor writes
`~/.cursor/projects/<slug>/agent-transcripts`. Those files do not contain
exit codes.

**Observed (tool source and a synthetic database).**

- deja-vu `internal/sources/cursor.go` at `7866b43` reads IDE chats from
  `state.vscdb`, table `cursorDiskKV`, keys `composerData:<id>` and
  `bubbleId:<id>:<bubble>`. Bubble `type` 1 is the user. On Linux the user
  directory is `~/.config/Cursor/User` unless `$XDG_CONFIG_HOME/Cursor/User`
  already exists; on macOS it is
  `~/Library/Application Support/Cursor/User`. The global database is
  `User/globalStorage/state.vscdb`. CLI transcripts are JSONL under
  `~/.cursor/projects/<encoded-path>/agent-transcripts/` (`CURSOR_CONFIG_DIR`
  moves `~/.cursor`). The same file says the transcript records no tool
  results.
- A synthetic `state.vscdb` with `composerData:comp-synthetic-1` and matching
  `bubbleId:` rows, plus one JSONL transcript, is materialized in
  `tests/synthetic_home.materialize_cursor_vscdb` and ingested by spindle.
- cass v0.11.0 stored one cursor conversation whose `source_path` ended in
  `state.vscdb/comp-synthetic-1`, with one user row and one agent row. It
  did not add a second conversation for the agent-transcript file.
- cass's README (clone `bdbb3db`) documents the macOS path
  `~/Library/Application Support/Cursor/User/` and `state.vscdb`. The Linux
  path above is what the v0.11.0 binary actually opened.

Third-party schema notes (not Cursor documentation, not this VM's
observation of a real database): [cursaves](https://github.com/Callum-Ward/cursaves/blob/main/docs/how-cursor-stores-chats.md),
[convoptics](https://github.com/brenoneill/convoptics/blob/main/docs/cursor-schema.md).
They agree on `composerData:` / `bubbleId:` and on type 1 = user, type 2 =
assistant. Treat field lists beyond what spindle reads (`type`, `text`,
`fullConversationHeadersOnly`, `workspaceProjectDir`, simple `toolResults`) as
unverified until a real owner database is read.

**Inferred.** Exit codes for Cursor IDE sessions, if they exist, are in
the bubble payload (`toolResults` or similar), not in the agent-transcript
JSONL. That is not yet confirmed against a real database.

## Rules and AGENTS.md

**Documented.** Project rules are `.cursor/rules/**/*.mdc` with frontmatter
`description`, `globs`, and `alwaysApply`. A plain `.md` file in that
directory is ignored. `AGENTS.md` is plain markdown at the project root or
in subdirectories; nested files combine with parents. User rule files may
also live in `~/.cursor/rules`.
Sources: [Rules](https://cursor.com/docs/rules),
[Rules help](https://prod.cursor.com/help/customization/rules).

## Skills

**Not verified in Cursor's docs during this pass.** Grok Build's settings
reference says it can scan Cursor skill directories
(`GROK_CURSOR_SKILLS_ENABLED`, default on) but does not list the path.
deja-vu's README says Cursor reads skills from `~/.agents/skills` among
other places. That is a deja-vu claim, not a Cursor doc. Leave the skill
path as unverified until M1.

## Doctor

`spindle doctor` stats:

- `<Cursor User>/globalStorage/state.vscdb`
- `<Cursor User>/workspaceStorage`
- `$CURSOR_CONFIG_DIR/projects` or `~/.cursor/projects`

It does not open the database or the JSONL files.