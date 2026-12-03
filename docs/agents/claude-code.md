# Claude Code

Verify paths with `spindle doctor`. The synthetic runs below used a home on
the VM that produced this repository; "What spindle ingests" records what was
later seen on a real macOS store.

## Sessions

**Documented.** Claude Code stores transcripts as JSONL at
`~/.claude/projects/<project>/<session-id>.jsonl`. `<project>` is the
working directory with non-alphanumeric characters replaced by `-`.
`CLAUDE_CONFIG_DIR` moves the whole `~/.claude` tree.
`CLAUDE_CODE_PROJECT_DIR_NAME` renames the `projects` directory. Each line
is a JSON object (message, tool use, tool result, model request, or
metadata). Anthropic describes that line format as internal and unstable.
Subagent transcripts live at
`~/.claude/projects/<project>/<session-id>/subagents/`.
Sources: [Manage sessions](https://code.claude.com/docs/en/sessions),
[Explore the .claude directory](https://code.claude.com/docs/en/claude-directory).

**Reported by owner.** Sessions are `~/.claude/projects/<slug>/*.jsonl`.

**Observed (synthetic, deja-vu `7866b43`).** Two files under
`~/.claude/projects/-Users-example-demo/` were reported by `deja doctor`
and indexed as 2 sessions / 6 messages. A `tool_result` with `is_error`
was stored as role `tool-output`. The same files were conversations in
cass v0.11.0 (`claude_code`, user and tool rows both present).

**Inferred.** Nothing beyond the documented slug rule. The synthetic
directory name `-Users-example-demo` matches that rule for
`/Users/example/demo`.

## What spindle ingests

**Observed** on a macOS store. Claude Code writes much more than typed input
as `user` rows.

- Typed text is `human`. Rows marked meta or compaction summary, rows whose
  `origin.kind` is not `human`, and scripted rows (`promptSource` `sdk` or
  `system` with no human origin) are not.
- Injected `<system-reminder>` and `<pasted_content>` blocks are removed. A
  slash command counts only for the arguments typed after it.
- Interrupt markers, `<bash-...>` and `<local-command...>` rows and task
  notifications are not turns.
- `tool_result` blocks inside `user` rows are tool turns; `is_error` adds an
  `error:` prefix.
- `isSidechain` rows and transcripts under `subagents/` are skipped, as is any
  session with no typed turn, which covers headless runs.
- Unreadable files, undecodable lines and counts of skipped transcripts are
  printed on stderr.

## Memory and rules

**Documented.** Global instructions: `~/.claude/CLAUDE.md`. Project
instructions: `CLAUDE.md` (and `CLAUDE.local.md`) at the project root.
Claude Code can load an `AGENTS.md` in place of `CLAUDE.md`. Project rules
are `.claude/rules/*.md`. Auto memory for the current project is
`~/.claude/projects/<project>/memory/MEMORY.md`, loaded at session start
while auto memory is on; topic files sit beside it and are linked from
`MEMORY.md`.
Source: [Explore the .claude directory](https://code.claude.com/docs/en/claude-directory).

**Not yet observed** on a real store. The synthetic home had no memory files.

## Skills

**Documented.** Project skills: `.claude/skills/<name>/SKILL.md`. User
skills: `~/.claude/skills/<name>/SKILL.md`. Same frontmatter shape.
Source: [Explore the .claude directory](https://code.claude.com/docs/en/claude-directory).

## Doctor

`spindle doctor` stats `~/.claude/projects`, or
`$CLAUDE_CONFIG_DIR/$CLAUDE_CODE_PROJECT_DIR_NAME` when those variables are
set. It does not open the JSONL files.
