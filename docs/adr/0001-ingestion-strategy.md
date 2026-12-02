# ADR-0001: Ingestion strategy

## Context

Spindle has to read local sessions from Claude Code, Codex, Cursor, and Grok
Build (Amp later) and score frustration in the human's own turns. Two existing
indexers already open those stores: [deja-vu](https://github.com/vshulcz/deja-vu)
and [cass](https://github.com/Dicklesworthstone/coding_agent_session_search).
The product value is after ingestion (scoring, attribution, proposals,
measurement), so the ingestion choice is which store is the system of record.

Both tools were run on this VM against a synthetic home. No real transcript
was opened. Commands, versions, and output excerpts are in
[evidence/2026-12-02-tool-runs.md](evidence/2026-12-02-tool-runs.md).

## Decision

Native adapters are the ingestion path. Each agent is a module that satisfies
the `Adapter` protocol. Spindle will keep its own SQLite database (schema
starts in M1).

`index_backed` stays in the tree as an unused stub. Spindle does not shell out
to deja-vu or cass, and it does not vendor either one.

## Alternatives

**deja-vu as the index (MIT).** Built from source at `7866b43` with Go 1.27.4
after the system Go 1.22.2 failed (`go: download go1.25 ... toolchain not
available`). On the synthetic home, `deja index` read Claude Code (2 sessions),
Codex (5), Cursor (2: IDE `state.vscdb` and a CLI transcript), Amp (1), and,
after the Grok `updates.jsonl` timestamps were JSON numbers rather than
strings, Grok (1). `deja friction --json` reported one wall,
`command not found: widget`, in 6 sessions across claude, codex, and grok,
with `min_sessions` 3. That is a recurring tool-error line, not a frustration
score. The on-disk index is a directory of `.bin` and `.gob` files
(`~/.cache/deja/index.db/`), not a documented SQLite schema. `deja show` on a
Codex rollout that contained both `event_msg`/`user_message` and
`response_item` messages returned the assistant line and the tool output and
not the human text. Those human turns are the signal spindle will score.
The subagent edge did come through (`spawned from codex-synth-1`).

**cass as the index (custom MIT).** Release binary v0.11.0 (sha256
`d7b3804847c0b39dd3831e82e4a40d85549147147196810805638f211c5c9812` of
`cass-linux-amd64.tar.gz`). `cass index --full` stored 10 conversations and
29 messages in SQLite (`agent_search.db`, migrations through version 23) and
kept the Codex `user_message` text, plus Claude Code, Cursor, Grok, and Amp.
The schema (`conversations`, `messages`, `agents`) is queryable. The license
is not plain MIT. The rider in `LICENSE` at commit `bdbb3db` says, in part:

> Notwithstanding any other provision of this License, no rights are granted
> to any Restricted Party. [...] You may not provide, disclose, distribute,
> sublicense, sell, lease, lend, host, make available, or otherwise permit
> access to the Software or any derivative work of the Software [...] to or
> for any Restricted Party.
>
> For purposes of this rider, "use" includes, without limitation: copying,
> modifying, merging, publishing, distributing, sublicensing, selling,
> transferring, making available, hosting, deploying, executing, benchmarking,
> testing, analyzing, indexing, or incorporating the Software or any Derivative
> Works into any dataset, training corpus, evaluation harness, or pipeline
> for machine learning or other automated systems.
>
> This rider applies to the Software and all Derivative Works. [...] any
> distribution of the Software or any Derivative Works must include this rider
> provision unmodified.

Restricted Parties are OpenAI, Anthropic, their affiliates, and anyone acting
for them. Vendoring or linking cass would make spindle a derivative work that
cannot stay MIT-only and that those parties may not use. Shelling out to a
separately installed `cass` binary is a narrower question (the user, not
spindle, would be exercising cass's license) and is still deferred: M1 needs
human turns and tool outcomes in spindle's own schema, which the native
adapters will read directly.

A from-source cass build was started (`cargo build --release -j 2` on the
pinned nightly `2026-08-31`, which rustup installed because
`rust-toolchain.toml` requires it). It had not finished when this ADR was
written. The run above is the release binary. The source tree inspected is
`bdbb3db` (2026-12-02), which is newer than v0.11.0 (2026-11-05).

**retro-agent (MIT, stdlib only).** Commit `3d49e57`. `retro archive` then
`retro scan` on the same home archived 6 sessions and `retro friction` scored
rework (flail, churn, retries), not user language. Claude `is_error` tool
results counted as errors; the synthetic Codex `Process exited with code 127`
lines did not (`ERR 0`). The scorecard had no Cursor, Grok, or Amp rows.
Useful as a metric reference. Not an ingestion dependency.

**Not run.** SpecStory (`getspecstory`, Apache-2.0) turns histories into
skills. ctx (`ctxrs/ctx`, Apache-2.0) is a context tool. agent-sessions is
MIT and a desktop app. lamarck has no `LICENSE` file in the clone at
`968dd97` and is Claude-only, so it is not usable from an MIT project.
retrospective-skill is MIT and a Claude skill, not a library.

## Consequences

M1 writes a parser per agent and a SQLite migration, and it records human
turns separately from tool results and assistant text. `deja friction` is the
wrong metric for the north star, even though the tool is MIT and it did index
the synthetic stores. cass's SQLite shape is the closer index, and its rider
is why that shape is not a dependency.

`spindle doctor` only stats paths. It does not read transcripts.

## Revisit when

- cass publishes a build under a plain MIT (or Apache-2.0) license with the
  rider removed, or
- deja-vu publishes a stable SQLite (or other documented) schema that retains
  Codex `user_message` events when `response_item`s are also present, or
- a native parser cannot be kept current and an external index is the only
  practical reader for one agent.
