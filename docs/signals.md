# Frustration signals

Evidence rules and design notes for the scorer. Weights are heuristic.

The north star is the one-shot rate: the share of tasks that finish with
zero corrective user turns, reported per agent, per repo, over time.
A corrective turn is a later human turn that tells the agent the previous
attempt was wrong, incomplete, or off-target. Defining that predicate is
M2 work. This file only says which evidence is allowed to feed it.

## Where the evidence may come from

**Reported by owner, from his own sessions (not copied here).** The
strongest frustration signal in that corpus was profanity in the human's
own typed turns. Rank it in tiers, and let a burst inside 20 minutes add
to the score. There is no global dictionary of swear words; the closest
public severity ranking is Ofcom's UK broadcast research (Mild /
Moderate / Strong for non-discriminatory language). Our weak / mid /
hard labels follow that shape. We do not copy Ofcom's word lists into
this tree.

| tier | Ofcom-shaped band | weight |
| --- | --- | --- |
| hard | Strong (not spelled here) | 6 |
| mid | Moderate / anger shorthand (not spelled here) | 3 |
| weak | Mild annoyance (not spelled here) | add-on only, not a hit by themselves |

Reference: Ofcom, *Public attitudes towards offensive language on TV and
Radio: Quick Reference Guide* (2021),
https://www.ofcom.org.uk/siteassets/resources/documents/research-and-data/tv-radio-and-on-demand-research/tv-research/offensive-language-quick-reference-guide.pdf

Only the human's typed turns count as the human speaking. Hook output,
system reminders, tool results, and assistant text are data about the
session. They are not the user's words, even when they quote the user or
contain the same tokens.

Tool errors and non-zero exit codes are evidence of a failed attempt.
They are not, by themselves, frustration.

A recurring pattern needs at least two episodes in at least two root
sessions. A subagent is never a second independent episode; Claude Code and
Codex subagent transcripts are not ingested. In M3, `spindle propose` applies a dev gate
instead: `--min-evidence` (default 2) requires at least that many findings
and that many distinct ingested sessions for the same `signal_kind` before
writing a proposal artifact. Orchestrator polling loops (the same
`wait_agent` / `sleep` pair repeated) are a real derailment, not idle time.

**Not yet observed on the owner's machine by this repository.** The notes
above are his report. M1's `spindle doctor` confirms store paths. M2
labels real tasks and checks whether these weights predict a corrective
turn. No quote from a real session belongs in this repo.

## Other signals to score, from the product spec

These are the classes the scorer has to be able to cite with a turn id
and a short excerpt. They are not yet weighted.

**Explicit (human turns only).** Corrections ("no", "not that"), the
profanity tiers above, all-caps instructions, the same instruction
repeated.

**Behavioral.** Interrupts (not yet ingested), rejected edits, reverts, re-prompting,
tool-error loops, the same failed command, permission denials,
re-explaining after compaction, abandoning a long task. Polling loops as
above.

**Outcome.** Task not achieved, or N corrective human turns before it was.

Deterministic checks first. An optional model, off by default, is only
for turns the checks cannot classify. M0 has neither.

## Current scoring rules

A **corrective turn** is a human turn that redirects after the agent has
already acted in that session. The deterministic rules recognize direct
corrections, negative feedback about the prior result, abandonment, or a
restated instruction after an intervening assistant or tool turn. Case and
profanity can be explicit signals on their own. They do not establish a correction.

**Repeated instructions** compare imperative clauses from the opening of the
current message with the previous eight human messages. The comparison ignores
case, sentence punctuation, and common courtesy prefixes. It preserves
negation and the instruction's target. It skips quoted blocks and starts a new
comparison window at an explicit task switch. The finding cites the earlier
turn sequence. The rules can miss paraphrases or misread ambiguous feedback.

**Tool errors** require a recorded failure flag or exit status. Ingest stores
available tool names, exit codes, outcomes, and status-check targets. Existing
databases keep their turns and findings through migration. Re-ingest to recover
metadata before scoring again. Unavailable outcomes stay unknown.

**Polling loops** require three pending status checks for the same identified
target without a terminal outcome for that target or a new human turn. Equal
tool output by itself does not count. Augment currently supplies known polling
envelopes through terminal reads and CLI subagent status results.

## What an external "friction" score is not

deja-vu's `friction` command, on the synthetic home, reported a tool-error
line that showed up in at least three sessions (`min_sessions` 3). See
[ADR-0001](adr/0001-ingestion-strategy.md). That is a useful cross-check
for "this command keeps failing". It does not read the profanity tiers,
and it is not the one-shot rate.

retro-agent's friction scorecard is rework structure (flail rate, churn,
retries). On the same home it counted Claude `is_error` results and did
not count the synthetic Codex exit line. Also not the one-shot rate.

## Synthetic fixtures

`tests/fixtures/<agent>.json` holds obviously fake turns for each class
above, with `cwd` `/Users/example/demo`. They are not transcripts. The
gitignore blocks `*.jsonl` so a real export cannot be committed under
the fixture tree by accident.
