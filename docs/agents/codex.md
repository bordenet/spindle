# Codex CLI

Verify paths with `spindle doctor`. "What spindle ingests" records what was
seen on a real macOS store.

## Sessions

**Documented.** Rollouts live under `$CODEX_HOME` (default `~/.codex`):

- `sessions/YYYY/MM/DD/rollout-*.jsonl`, with cold files compressed to
  `.jsonl.zst`
- `archived_sessions/` for the same JSONL after archival
- `session_index.jsonl` at the Codex home: append-only
  `{"id","thread_name","updated_at"}` rows; the newest line for an id wins
- `history.jsonl` at the same home

A rollout line has `type` and `payload`. `session_meta` carries the thread
id and cwd. `response_item` carries messages and `function_call` /
`function_call_output`. `event_msg` carries events including
`user_message`. A subagent rollout records
`source.subagent.thread_spawn.parent_thread_id` (Codex source at the
`session_index.rs` path below; the parent field is what deja-vu reads from
the rollout, see Observed).
Sources: OpenAI Codex
[`codex-rs/rollout/src/session_index.rs`](https://github.com/openai/codex/blob/main/codex-rs/rollout/src/session_index.rs)
and
[`codex-rs/rollout/src/lib.rs`](https://github.com/openai/codex/blob/main/codex-rs/rollout/src/lib.rs)
(`SESSIONS_SUBDIR`, `ARCHIVED_SESSIONS_SUBDIR`). Layout summaries that
match those names: [Termdeck](https://termdeck.io/guides/where-codex-cli-stores-sessions),
[groundedby](https://groundedby.com/agents/codex) (third-party, not OpenAI).

**Reported by owner.** `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl`,
`~/.codex/archived_sessions/*.jsonl`, plus a session index. Human turns
are `event_msg` with payload type `user_message`. Subagent rollouts carry
`parent_thread_id`.

**Observed (synthetic).** deja-vu `7866b43` found 5 files under `~/.codex`
and called 1 unrecognised (`session_index.jsonl`). It indexed 5 sessions.
`deja show` on the parent printed `spawned 1 session: codex-child`; the
child printed `spawned from codex-synth-1`. The same `show` omitted the
`user_message` text when `response_item` messages were also in the file.
cass v0.11.0 stored all 5 rollouts, including the archived one, and kept
the five human sentences as `role=user`. cass did not make
`session_index.jsonl` its own conversation.

**Inferred.** A reader that prefers `response_item` and drops `event_msg`
when both exist will lose the human turn. Spindle's parser has to keep
`user_message` even when a `response_item` repeats or replaces it. That
drop was observed in deja-vu, not assumed.

## What spindle ingests

**Observed** on a macOS store.

- Typed text comes from `item_completed` `UserMessage` events, else
  `user_message` events, else `response_item` user messages. A lesser source
  counts only for turns recorded before the better one begins that it does not
  repeat, as when an older session is resumed by a newer Codex.
- In `response_item` messages, a block that is a lone tag, a wrapped
  `<name>...</name>` pair or an `AGENTS.md` header is injected context.
- The first `session_meta` row names the file's thread. Subagent rollouts
  (`source.subagent`) and rollouts with no typed turn are skipped.
- `function_call_output` and `custom_tool_call_output` are tool turns. A
  non-zero `exit_code`, `isError`, or `Script failed` adds an `error:` prefix.
- Unreadable files, undecodable lines and counts of skipped rollouts are
  printed on stderr.
- Compressed `.jsonl.zst` rollouts are not read.

## Memory and rules

**Documented.** Global: `~/.codex/AGENTS.md`, or `AGENTS.override.md` if
that file exists. Project: from the repo root down to the working
directory, `AGENTS.override.md` then `AGENTS.md`, one file per directory.
Source: [Custom instructions with AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md).

## Skills

**Documented.** Repo skills: `.agents/skills` walked from the working
directory up to the repo root. User skills: `~/.agents/skills`. Admin:
`/etc/codex/skills`. OpenAI has described `~/.codex/skills` as the legacy
directory.
Sources: [Build skills](https://learn.chatgpt.com/docs/build-skills.md),
[Customization](https://learn.chatgpt.com/docs/customization/overview),
[openai/codex#14337](https://github.com/openai/codex/issues/14337).

**Not yet observed** as files on a real Codex home.

## Doctor

`spindle doctor` stats `$CODEX_HOME/sessions`,
`$CODEX_HOME/archived_sessions`, and `$CODEX_HOME/session_index.jsonl`.
Default `CODEX_HOME` is `~/.codex`. It does not open the files.
