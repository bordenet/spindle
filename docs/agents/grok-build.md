# Grok Build

xAI's `grok` coding CLI. Not yet observed on the owner's machine. Verify
paths in M1 with `spindle doctor`.

## Sessions

**Documented.** Sessions are stored under `~/.grok/sessions/`, keyed by
working directory. `GROK_HOME` (default `~/.grok`) relocates config, auth,
sessions, skills, plugins, and logs. Resume with `grok --resume`.
The CLI user guide in the grok-build repository describes the directory as:

```text
~/.grok/sessions/<encoded-cwd>/<session-id>/
  summary.json
  updates.jsonl
  chat_history.jsonl
  ...
```

`updates.jsonl` is the authoritative conversation log (user prompts, agent
responses, tool calls). The encoded directory name is the URL-encoded
working directory, or a slug plus a hash when that name would exceed 255
bytes.
Sources: [Sessions](https://docs.x.ai/build/features/sessions),
[Settings reference](https://docs.x.ai/build/settings/reference)
(`GROK_HOME`),
[user guide in grok-build](https://github.com/xai-org/grok-build/blob/main/crates/codegen/xai-grok-pager/docs/user-guide/17-sessions.md).

**Observed (synthetic, deja-vu `7866b43` and cass v0.11.0).** A session
directory
`sessions/workspace%2FUsers%2Fexample%2Fdemo/<id>/{summary.json,updates.jsonl}`
was found by `deja doctor`. Indexing produced 0 messages while `timestamp`
was an RFC3339 string, and 1 session / 3 messages after `timestamp` was a
JSON number (`user_message_chunk`, `agent_message_chunk`, `tool_call`).
The `timestamp` field in that deja-vu parser is `json.Number`. cass stored
the same file as agent `grok` with one user row, one agent row, and one
tool row. `summary.json` fields used here (`info.id`, `info.cwd`,
`created_at`, `updated_at`) match deja-vu's fixture and parser, and the
user guide's description of `summary.json` as the metadata index.

**Observed (deja-vu source only).** The same build also reads
`$GROK_HOME/grok.db` (`DEJA_GROK_DB` overrides it) and refuses write-back
for sessions that came from that database. The xAI pages fetched for this
note do not mention `grok.db`. Doctor still stats the file so a machine
that has it shows up. Whether current Grok Build writes it is unverified.

**Inferred.** Nothing about compaction or subagent directories beyond the
user guide's `subagents/` metadata folder. Not parsed.

## Memory

**Documented.** Cross-session memory is off unless `GROK_MEMORY=1` or
`[memory] enabled = true`. The CLI can clear it
(`grok memory clear [--workspace|--global|--all]`) and the TUI exposes
`/memory`, `/flush`, and `/dream` ("Run memory consolidation").
Sources: [Settings reference](https://docs.x.ai/build/settings/reference),
[CLI reference](https://docs.x.ai/build/cli/reference),
[Modes and commands](https://docs.x.ai/build/modes-and-commands).

**Not found in those pages:** the directory that holds the memory files.
`https://docs.x.ai/llms-full.txt` fetched on 2026-12-02 mentions the
commands and the switch, and does not name a `~/.grok/memory` path. Treat
the on-disk memory layout as unverified.

## Rules and skills

**Documented.** Rules, walked from the repo root to the working directory,
with deeper files winning: `AGENTS.md`, `Agents.md`, `AGENT.md`,
`CLAUDE.md`, `Claude.md`, `CLAUDE.local.md`, plus `*.md` in `.grok/rules/`
(and, for compatibility, `.claude/rules/` and `.cursor/rules/`). Global
rules come from `~/.grok/`. Skills: `./.grok/skills/` (walked up to the
repo root), `~/.grok/skills/`, enabled plugins, `[skills] paths`, and
`~/.agents/skills/`.
Sources: [AGENTS.md](https://docs.x.ai/build/features/project-rules),
[Skills, plugins, and marketplaces](https://docs.x.ai/build/features/skills-plugins-marketplaces).

## Doctor

`spindle doctor` stats `$GROK_HOME/sessions`, `$GROK_HOME/grok.db`, and
`$GROK_HOME/skills`. It does not open them.
