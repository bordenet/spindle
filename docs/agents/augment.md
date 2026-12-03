# Augment

Spindle reads the local files of two Augment surfaces: the Auggie CLI and the
Augment VS Code extension. Both are ingested as agent `augment`. It does not
call the network or the `auggie` command, and it never writes into an Augment
store.

## Sessions

**Observed** on one macOS machine (Auggie 1.2.3, VS Code extension 0.904.1).
The formats are not taken from published documentation and may change.

| Store | Path | Shape |
| --- | --- | --- |
| CLI, current | `~/.augment/sessions-v2/<cwd-slug>/<id>.jsonl` | `session` header (`version` 3), then `message` rows |
| CLI, legacy | `~/.augment/sessions/<id>.json` | `sessionId`, `chatHistory[].exchange` |
| VS Code | `<Code user dir>/workspaceStorage/<hash>/Augment.vscode-augment/augment-kv-store/` | LevelDB, `exchange:<conversation>:<uuid>` JSON values |

`AUGMENT_CACHE_DIR` moves both CLI stores. `AUGGIE_CODING_AGENT_DIR` moves the
current CLI store only and takes precedence for it. Both variables apply even
when `--home` is given. The Code user directory is
`~/Library/Application Support/Code/User` on macOS, `%APPDATA%\Code\User` on
Windows and `~/.config/Code/User` elsewhere. Only the macOS path was observed.

## What becomes a turn

| Source | Role |
| --- | --- |
| CLI `user` text; `request_message` (legacy and VS Code) | human |
| CLI `assistant` text; `response_text` | assistant |
| CLI `toolResult`, `bashExecution`; `tool_result_node` | tool |

- Tool outcomes use `isError`, `is_error`, and recorded shell exit codes.
  CLI v2 results include the tool name. Exchange histories match the result
  to its call by ID. Status checks can retain a process or subagent handle
  when the result envelope supplies one.
- Leading expanded `<skill ...>` blocks are removed, each up to a `</skill>`
  on its own line. Text typed after them is kept.
- Hook context, background and subagent notifications, compaction and chat
  summaries, checkpoint delimiters, thinking, images and IDE state are not
  turns.
- A session with no typed turn is skipped.

## One session per id

- CLI: the current store replaces the legacy one. Between two current copies
  the newer, then longer, one wins.
- A CLI session replaces a VS Code conversation with the same id.
- VS Code: a conversation found in several workspaces is merged, and takes the
  folder of the workspace holding most of it. An unanswered `sent` placeholder
  that shares a timestamp and text with a finished exchange is dropped.
  Exchanges without a timestamp are never combined.

## Reading LevelDB

`spindle.adapters.leveldb` is a small standard-library reader for logs and
sorted tables, uncompressed or Snappy. It takes no lock, does not replay the
manifest and does not verify checksums. A file or record it cannot decode is
reported on stderr, and the rest of the store is still read. Without checksums,
some damage can still pass unnoticed.

## Known limits

- Tool results without recorded outcome metadata stay unknown. For shell
  tools, only known result envelopes supply an exit code. Output text alone
  cannot establish a failure or a polling loop.
- CLI rows are read in file order. Branched histories are not unwound; none
  were observed.
- Augment's JetBrains plugin and hosted sessions are not read.

## Memory and skills

**Observed** directories: `~/.augment/rules` and `~/.augment/skills`. Spindle
does not read or write them.
