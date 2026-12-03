# spindle

Your coding agent forgets. A new session starts cold, repeats yesterday's bad
edit, and you type the same correction again. Spindle reads those sessions
offline, flags signs of friction, and generates reviewable proposals. The goal
is fewer repeat corrections on completed work.

You stay in control. Proposals are diffs you accept or reject. Spindle never writes into your agent stores.

This is not another `CLAUDE.md`. Instruction files, `AGENTS.md`, and skills
are in-band guardrails for the *next* turn. They grow, get split into
skills, and still cannot see the same failure across yesterday's sessions or
across Claude Code, Codex, Cursor, and Grok Build. Vendor "memories" help
inside one product. Spindle is the out-of-band curator: review the day's
transcripts, isolate recurring problems, and propose catalog updates so a
fix learned on one agent can roll to the others after you accept it.

If you run a frontier orchestrator that dispatches cheaper child workers,
the expensive model should not keep relearning the same repair. Spindle is
meant to catch that pattern offline and propose memory or skill changes for
the fleet. Longer argument:
[Why not just `CLAUDE.md`?](docs/why-not-claude-md.md).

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

## What works today (M10, plus Augment ingest)

M1 adds ingestion; M2 adds scoring; M3 adds proposals; M4 adds `spindle run`;
M5 adds `spindle report` and wires report into `run`. M6 adds a native parser
for **legacy local Amp thread JSON** under `~/.local/share/amp/threads` (or
`$XDG_DATA_HOME/amp/threads`). M7 adds **Cursor IDE composer sessions** from
global `state.vscdb` (`composerData:` / `bubbleId:` in `cursorDiskKV`), alongside
existing Cursor CLI `agent-transcripts` JSONL. **Hosted ampcode.com threads**
and **hosted-only Cursor chats with no local DB rows** are out of scope. The
nightly entry point is ingest → score → segment → propose → report for one
`--home`. M8 adds `spindle show` to inspect a single finding from the database.
M9 added `spindle measure`. M10 adds `spindle segment`, which splits each
session into tasks: a new task starts at a non-corrective human turn after the
agent has already acted in the current task. `spindle measure` reports the
one-shot rate over those tasks (zero `corrective_turn` findings in the task
range), overall and per agent, repo (`cwd`), and day.
Augment is ingested from the Auggie CLI (current and legacy stores) and from
the VS Code extension's local conversations; see
[docs/agents/augment.md](docs/agents/augment.md). The Claude Code and Codex
parsers keep only typed text as human turns, keep tool results, date each
session, and skip subagent transcripts. For Augment, Claude Code and Codex, a
session nobody typed into is not ingested.
Agent stores are read-only. Secrets are redacted before anything is written to
the spindle database.

Shipped:

- Python package and `spindle` CLI
- `spindle doctor`: read-only check that local agent store paths exist
- `spindle ingest`: native parsers for Claude Code, Codex, Grok Build, Cursor
  CLI agent-transcripts, Cursor IDE `state.vscdb` composer bubbles, legacy
  local Amp thread files (one JSON per thread), and Augment (Auggie CLI and
  VS Code extension)
- `spindle score`: deterministic signals from recorded tool outcomes and human
  feedback across turns, stored in SQLite with stable ids (session + turn + class)
- `spindle propose`: reviewable `.md` and `.diff` artifacts under
  `<home>/.spindle/proposals/`, grouped by recurring `signal_kind`, citing
  `score_findings` (never writes agent memory or skill files)
- `spindle report`: summary of sessions, turns, finding counts by `signal_kind`,
  and proposal ids under `<home>/.spindle/reports/spindle-summary.md` (default)
  or `.html` with `--format html`; overwrites on each run (idempotent path)
- `spindle run`: chains ingest, score, segment, propose, and report with the
  same `--home`, optional repeated `--agent`, optional `--since`, and
  `--min-evidence` (default 2); stops on the first failing step
- `spindle show`: read-only print of one `score_findings` row plus the cited
  turn's role and body (and optional neighbor turns) for a stable
  `finding_id`; stdout only
- `spindle segment`: writes `tasks` rows for each session using the sealed cut
  rule (non-corrective human turn after agent activity starts a new task)
- `spindle measure`: read-only task one-shot rate on stdout. A task is
  one-shot when it has zero `corrective_turn` findings in its turn range.
  Rates print overall and per agent, repo (`cwd`), and day. `--since
  YYYY-MM-DD` compares before and on-or-after windows. No number in this
  repository is a measured rate from a real home
- SQLite schema: sessions, turns, `score_findings`, `tool_outcomes`, and `tasks`
- Stdlib redaction before persist
- Docs for agent store layouts, signal rules, and the ingestion ADR
- CI: ruff, mypy `--strict` on `src`, pytest, gitleaks over full history

Not built yet. These commands exit non-zero and print `not implemented yet`
(except `apply`, which dry-run refuses to touch agent stores):

- Attribution, clustering

M10 landed under an operator waiver of the feature-expansion hold so both
Macs can run the same task-segmented measure. Further feature expansion
stays on hold pending
[product validation](docs/m0-status.md#product-validation). Next candidate
after that: attribution of recurring failures across tasks.

## One-shot rate

The success metric is the one-shot rate: the share of tasks finished with
zero corrective user turns. `spindle segment` cuts tasks inside a session; a
new task starts at a human turn that is not labeled `corrective_turn` and
that follows assistant or tool activity in the current task. Soft
continuations without a corrective label still open a new task. A task is
one-shot when it has zero `corrective_turn` findings in its turn range.
`spindle measure` prints that share per agent, per repo (`sessions.cwd`),
and per day. Spindle labels corrective turns in M2 (see `docs/signals.md`).
No number in this repository is a measured one-shot rate from a real home.

## Quickstart

On macOS or Linux, clone the repo and run the installer. It uses [uv](https://docs.astral.sh/uv/)
to set up Python 3.12 and Spindle. If uv is missing, the script uses `curl` to
install it in the checkout. The first install may need internet access.

```sh
git clone https://github.com/bordenet/spindle.git
cd spindle
./install.sh
```

Run `./install.sh --agent augment` to ingest only Augment sessions, including
Auggie CLI logs. Scoring, proposals, and reports use every session already in
the selected `.spindle` database. The summary is written to
`~/.spindle/reports/spindle-summary.md` and proposals go in `~/.spindle/proposals/`.
Sessions with zero findings still produce a report. Run `./install.sh --help` for options.

`spindle doctor` checks whether the usual Claude Code, Codex, Cursor, Grok
Build, Amp, and Augment store paths exist under your home directory. It does not
open session files. Pass `--home` to point it at another home directory (useful
for tests).

`spindle ingest` reads those stores and writes `~/.spindle/spindle.db`. Pass
`--agent` to limit agents (repeatable). Pass `--home` when testing against a
synthetic home. Re-running ingest for the same session id replaces turns in
place (idempotent). Ingest never deletes a session that a store or parser no
longer yields, and warns while a database holds rows an earlier version wrote.
Such rows can include sessions that are now skipped, with weaker redaction. To
drop them, remove `~/.spindle/spindle.db` and run again; sessions whose source
files are gone will not come back. Proposals and reports already written under
`~/.spindle` are separate files.

`spindle score` reads the spindle database under `--home` (default: your home),
uses recorded tool outcomes and nearby human turns, and writes `score_findings`.
Re-running score replaces findings for the whole database. Existing databases
upgrade in place. Re-ingest available sessions to recover tool outcomes from the
source logs. Missing outcomes stay unknown. One-shot rates across scorer versions
reflect the changed detection rules.

`spindle propose` reads `score_findings`, groups by `signal_kind`, and writes
paired `{proposal_id}.md` and `{proposal_id}.diff` files under
`<home>/.spindle/proposals/` when a kind has at least `--min-evidence` findings
and sessions (default 2). Re-running propose overwrites the same ids and removes
stale files (idempotent). Nothing is applied into agent stores automatically.

`spindle apply` is a dry-run placeholder only: it refuses to write into agent
paths.

`spindle report` reads the spindle database and proposal directory under
`--home` and writes `<home>/.spindle/reports/spindle-summary.md` (or
`spindle-summary.html` with `--format html`). The file lists session and turn
counts, finding counts grouped by `signal_kind`, and proposal ids (or an empty
state). It uses aggregates only, not transcript excerpts. Re-running overwrites
the same path.

`spindle run` is the nightly-shaped entry point: ingest, score, propose, and
report for one `--home`. Optional `--agent` (repeatable), `--since`, and
`--min-evidence` match ingest and propose. It stops and returns the first
non-zero exit from those steps (including report). No launchd plist is installed
or shipped.

`spindle show` reads `<home>/.spindle/spindle.db` and prints one finding to
stdout. Pass the stable `finding_id` from score or propose output. Unknown ids
exit non-zero with a clear message. `--home` matches other commands.

## Privacy

- Agent stores are read-only. Spindle must not write into `~/.claude`,
  `~/.codex`, Cursor's `state.vscdb`, `~/.grok`, `~/.augment`, VS Code's
  workspace storage, or Amp's thread directory.
- The Python package makes no network calls. No telemetry, no account, no
  cloud service.
- Redaction runs before persistence. There is no switch that turns it off. It
  covers common credential shapes only, so treat the spindle database as
  sensitive. Deleted rows are overwritten (`secure_delete`).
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

| Path | What it is |
| --- | --- |
| `src/spindle/adapters/` | `Adapter` protocol, store paths, and ingest parsers |
| `src/spindle/schema/` | SQLite schema for sessions, turns, findings, outcomes, tasks |
| `src/spindle/score/` | Frustration signal detection and persist |
| `src/spindle/segment/` | Task cuts within a session |
| `src/spindle/propose/` | Proposal artifacts from score findings |
| `src/spindle/report/` | Local summary reports from DB and proposals |
| `src/spindle/redact/` | Redaction before persist |
| `src/spindle/run/` | Ingest → score → segment → propose → report |
| `src/spindle/show/` | Single-finding display from SQLite |
| `src/spindle/measure/` | Task one-shot rate from segmented tasks |
| `src/spindle/cli.py` | CLI entry points |
| `docs/why-not-claude-md.md` | How spindle relates to `CLAUDE.md`, skills, and memories |
| `docs/adr/0001-ingestion-strategy.md` | Why ingestion is native adapters |
| `docs/agents/` | Session, memory, and skill paths per agent |
| `docs/signals.md` | How frustration evidence is allowed to be counted |
| `docs/milestones/` | M1 through M10 acceptance packets |
| `docs/cos/` | Embedded Chief-of-Staff kit (from [chief-of-staff](https://github.com/bordenet/chief-of-staff)) |
| `docs/m0-status.md` | Early milestone checklist |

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
