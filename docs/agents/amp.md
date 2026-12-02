# Amp

Spindle ingests **legacy local thread JSON** from the paths below. Amp builds
from 0.0.1774963753 (2026-03-31) onward keep threads on ampcode.com; spindle
does not call the network, the Amp CLI, or `amp threads export`. Hosted threads
remain out of scope until someone adds an explicit export path.

## Sessions

**Documented (product).** A thread is one conversation and has a URL on
ampcode.com. The manual page fetched for this note does not describe a
local directory or a file schema.
Source: [Threads](https://ampcode.com/docs/threads).

**Shipped in M6 (local only).** One `*.json` file per thread under
`$XDG_DATA_HOME/amp/threads`, or `~/.local/share/amp/threads` when
`XDG_DATA_HOME` is unset. The parser requires `id`, a numeric `created`
timestamp, and `messages[]` whose `content` is a list of blocks. User and
assistant messages contribute `type: "text"` blocks; `type: "tool_result"`
blocks become tool turns. Layout follows what deja-vu and cass read for
legacy disk, not current server-backed clients.

**Observed (other readers).**

- deja-vu `7866b43` reads the same directory and shape; it does not run
  `amp threads export`.
- cass v0.11.0's README lists `~/.local/share/amp` and VS Code storage.
  On the synthetic home it stored one `amp` conversation from
  `~/.local/share/amp/threads/T-synthetic-amp-1.json`.
- Third-party notes that call the local directory a legacy store include
  [txcript's Amp format note](https://docs.rs/crate/txcript/latest/source/docs/formats/amp.md)
  and [Hansard](https://www.hansard.dev/imports/amp/). Those are not Amp
  documentation.

**Out of scope (M6).** Threads that exist only on ampcode.com, VS Code
storage blobs, settings/MCP integration files, and any flow that requires
logging in or exporting from Amp's service.

## Memory and skills

**Not verified.** No Amp manual page for on-disk memory or skills was
fetched in this pass. deja-vu installs guidance into Amp's settings file
(`~/.config/amp/settings.json`, overridable with `AMP_SETTINGS_FILE`).
That is an integration path, not a session store.

## Doctor

`spindle doctor` stats `$XDG_DATA_HOME/amp/threads` or
`~/.local/share/amp/threads`. Missing is normal on a machine that only uses
hosted threads. Doctor does not call `amp` and does not use the network.