# spindle

Offline consolidation for AI coding-agent memory. Spindle reviews local session
transcripts after the fact, looks for signs a task did not succeed on the first
try, and (in later milestones) proposes reviewable changes to memories, rules,
and skills.

Named for sleep spindles: bursts of brain activity during sleep that are linked
to consolidating the day's experiences, preferentially the emotionally
significant ones. Frustration in a session is the signal that something is
worth learning from.

Milestone M0 is a scaffold. Ingestion, scoring, proposals, and measurement are
not implemented yet. Nothing in this repository claims those behaviors work.

The idea follows Lamis Mukta's talk on out-of-band memory consolidation
("dreaming") at AI Native DevCon London 2026:
<https://x.com/AmitSha77280075/status/2127273922739773636>.

Agent transcript stores are read-only. Spindle does not phone home.
