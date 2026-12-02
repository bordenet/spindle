# Amp

Stub. Amp is out of scope until **M6**. This note records where a reader would
look, and what is not known.

Not yet observed on the owner's machine.

## Sessions

**Documented (product).** A thread is one conversation and has a URL on
ampcode.com. The manual page fetched for this note does not describe a
local directory or a file schema.
Source: [Threads](https://ampcode.com/docs/threads).

**Observed (other readers, plus one synthetic file).**

- deja-vu `7866b43` reads one JSON file per thread under
  `$XDG_DATA_HOME/amp/threads`, or `~/.local/share/amp/threads` when
  `XDG_DATA_HOME` is unset. Its parser requires `id`, a numeric `created`,
  and `messages[]` whose `content` is a list of blocks. The same README
  says Amp builds from `0.0.1774963753` (2026-03-31) keep threads on
  ampcode.com and that deja-vu does not run `amp threads export`.
- cass v0.11.0's README lists `~/.local/share/amp` and VS Code storage.
  On the synthetic home it stored one `amp` conversation from
  `~/.local/share/amp/threads/T-synthetic-amp-1.json` (one user row, one
  agent row).
- Third-party notes that call the local directory a legacy store, and
  current clients server-backed, include
  [txcript's Amp format note](https://docs.rs/crate/txcript/latest/source/docs/formats/amp.md)
  and [Hansard](https://www.hansard.dev/imports/amp/). Those are not Amp
  documentation. The "legacy" conclusion is theirs. The only first-party
  statement used here is the threads page, which talks about URLs and not
  about disk.

**Inferred.** A local-only spindle cannot see current Amp threads unless
the user exports them. M6 has to decide between "read leftover local JSON"
and "require an export". No choice is made in M0.

## Memory and skills

**Not verified.** No Amp manual page for on-disk memory or skills was
fetched in this pass. deja-vu installs guidance into Amp's settings file
(`~/.config/amp/settings.json`, overridable with `AMP_SETTINGS_FILE`).
That is an integration path, not a session store.

## Doctor

`spindle doctor` stats `$XDG_DATA_HOME/amp/threads` or
`~/.local/share/amp/threads`. Missing is the expected result on a machine
that only uses hosted threads. Doctor does not call `amp` and does not
use the network.
