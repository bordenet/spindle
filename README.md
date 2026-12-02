# spindle

Your coding agent forgets. A new session starts cold, repeats yesterday's bad edit, and you type the same correction again. Spindle is the offline pass that reads those sessions later, finds the frustration, and proposes changes to memories and skills so the next run gets it right the first time.

You stay in control. Proposals are diffs you accept or reject. Spindle never writes into your agent stores.

The name comes from [sleep spindles](https://en.wikipedia.org/wiki/Sleep_spindle): short bursts of brain activity during sleep that help lock in the day's experiences, especially the emotionally charged ones. Frustration in a session is the signal that something is worth learning from.

Spindle is inspired by Lamis Mukta (Anthropic),
[Learning While You Sleep: Beyond Memory to Dreaming](https://www.youtube.com/watch?v=tTcxVv8HHNw)
at AI Native DevCon London 2026. Her talk is about dreaming at the scale the
big AI labs can build. This repo is an attempt for mere mortals: a local,
offline tool one person can run over their own coding-agent sessions.
Memory written inside a single session cannot see patterns across sessions.
As Mukta put it: "when you get frustrated that your agent keeps making the
same mistake over sessions, it just doesn't understand how frustrating that
is, because it has a new context window in each of those."

[![Watch Mukta's talk on YouTube](https://img.youtube.com/vi/tTcxVv8HHNw/maxresdefault.jpg)](https://www.youtube.com/watch?v=tTcxVv8HHNw)

## What works today (M0)

M0 is the scaffold. You can install the CLI and run `spindle doctor`. Nothing
here reads your sessions or changes memory files yet.

Shipped:

- Python package and `spindle` CLI
- `spindle doctor`: read-only check that local agent store paths exist
- Docs for agent store layouts, signal rules, and the ingestion ADR
- CI: ruff, mypy `--strict` on `src`, pytest, gitleaks over full history

Not built yet. These commands exit non-zero and print `not implemented in M0`:

- Ingestion, redaction, task segmentation
- Frustration scoring, attribution, proposals, reports
- One-shot measurement

After M0, spindle will review local transcripts from Claude Code, Codex,
Cursor, and Grok Build (Amp later), look for tasks that failed on the first
try, and propose reviewable diffs to memories, rules, and skills.

## One-shot rate

The success metric, once measurement exists, is the one-shot rate: the share
of tasks finished with zero corrective user turns. A corrective turn is a
later human turn that says the previous attempt was wrong, incomplete, or
off-target. Report it per agent, per repo, over time. Spindle does not
compute it yet. No number in this repository is a measured one-shot rate.

## Quickstart

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/bordenet/spindle.git
cd spindle
uv sync --group dev
uv run spindle doctor
uv run spindle ingest    # exits 1: not implemented in M0
```

`spindle doctor` checks whether the usual Claude Code, Codex, Cursor, Grok
Build, and Amp store paths exist under your home directory. It does not open
session files and it does not create `~/.spindle`. Pass `--home` to point it
at another home directory (useful for tests).

`spindle run` is the command a nightly job would call later (ingest, score,
propose, report). It is not implemented. No launchd plist is installed or
shipped.

## Privacy

- Agent stores are read-only. Spindle must not write into `~/.claude`,
  `~/.codex`, Cursor's `state.vscdb`, `~/.grok`, or Amp's thread directory.
- The Python package makes no network calls. No telemetry, no account, no
  cloud service.
- Redaction of secrets before analysis is part of the design and is not
  implemented yet. There will be no switch that turns it off silently.
- Proposals, when they exist, are diffs a person applies. Nothing is written
  into a memory file in place.
- Do not commit transcripts. `.gitignore` blocks `*.jsonl`, `*.vscdb`,
  `.spindle/`, and `fixtures/real/`. CI runs gitleaks over the full git
  history. Fixtures in this repo are synthetic only, with paths under
  `/Users/example`.

## Out of scope for v0

- No runtime memory server, MCP server, or in-session hooks
- No cloud service, account, or telemetry
- No auto-applying changes to memory or skill files
- No vendor-only feature that cannot work across supported agents

## Layout

| Path | What it is in M0 |
| --- | --- |
| `src/spindle/adapters/` | `Adapter` protocol and per-agent path stubs |
| `src/spindle/cli.py` | CLI entry points |
| `docs/adr/0001-ingestion-strategy.md` | Why ingestion is native adapters |
| `docs/agents/` | Session, memory, and skill paths per agent |
| `docs/signals.md` | How frustration evidence is allowed to be counted |
| `docs/m0-status.md` | Milestone checklist |

## Development

```sh
uv sync --group dev
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src
uv run pytest
```

## License

MIT. Copyright 2026 Matt Bordenet. See [LICENSE](LICENSE).
