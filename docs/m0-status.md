# M0 status

Scaffold only. M1 (ingest) has not been started.

## Done

- Repository, MIT license, gitignore for session artifacts, gitleaks on
  commit and in CI over full history.
- Package layout, `Adapter` protocol, path stubs, `spindle` CLI.
  `spindle doctor` stats store paths. Every other command exits 1 with
  `not implemented in M0`.
- ADR-0001 from actually running deja-vu, cass, and retro-agent on a
  synthetic home. Agent notes in `docs/agents/`. Signal rules in
  `docs/signals.md`. Synthetic fixtures in `tests/fixtures/`.

## How it was checked

`uv run ruff check`, `uv run ruff format --check`, `uv run mypy --strict src`,
and `uv run pytest` on this branch. Tool-evaluation commands and output
excerpts are in `docs/adr/evidence/2026-12-02-tool-runs.md`. Those tools were
not pointed at `/home/ubuntu`.

## Left

- Parsers, SQLite migrations, redaction, segmentation, scoring, attribution,
  clustering, proposals, reports, measurement, launchd. All of that is M1
  or later.
- A from-source build of cass was started and had not finished. The cass
  evidence is the v0.11.0 release binary. The source inspected is a later
  commit (`bdbb3db`).
- Grok Build's on-disk memory directory was not in the docs that were
  fetched. Amp's current local transcript path is not in Amp's threads
  page. Cursor skill directories were not confirmed in Cursor's docs.
- No path in `docs/agents/` has been checked on the owner's Mac.

## Decisions that need a human

- ADR-0001 picks native adapters and refuses to vendor cass because of the
  OpenAI/Anthropic rider. If the project should shell out to a user-installed
  `cass` or `deja` anyway, that is a change to the ADR.
- Profanity tier weights in `docs/signals.md` are the owner's report, copied
  as design notes. They are not validated.
- Repo topics were not set. `gh repo edit --add-topic` returned HTTP 403
  (`Resource not accessible by integration`) for
  `ai-agents`, `claude-code`, `codex`, `cursor`, `memory`, and
  `developer-tools`. Someone with permission to edit repository metadata
  needs to add them.
