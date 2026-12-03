#!/usr/bin/env bash
set -euo pipefail

uv_options=()
if [[ ${1:-} == -v || ${1:-} == --verbose ]]; then
    uv_options+=(--verbose)
    shift
fi

if [[ ${1:-} == -h || ${1:-} == --help ]]; then
    cat <<'EOF'
Usage: ./install.sh [--verbose] [spindle run options]

Install Spindle and run local ingestion, scoring, proposals, and reporting.
With no options, scan all supported agent stores in your home directory.

  --agent NAME        Limit ingestion to an agent (repeatable, e.g. augment)
  --home PATH         Read stores and write .spindle under this directory
  --since DATE        Ingest sessions updated on or after this date
  --min-evidence N    Set the minimum evidence for a proposal (default: 2)
  -v, --verbose       Show uv installation and environment details
  -h, --help          Show this help
EOF
    exit 0
fi

umask 077
repo_dir=$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if command -v uv >/dev/null 2>&1; then
    uv_bin=uv
else
    uv_dir="$repo_dir/.cache/uv/bin"
    uv_bin="$uv_dir/uv"
    if [[ ! -x $uv_bin ]]; then
        if ! command -v curl >/dev/null 2>&1; then
            printf 'install.sh: install curl or uv to continue.\n' >&2
            exit 1
        fi
        curl --proto '=https' --tlsv1.2 -fsSL https://astral.sh/uv/0.13.12/install.sh |
            UV_UNMANAGED_INSTALL="$uv_dir" sh
    fi
fi

exec "$uv_bin" run ${uv_options[@]+"${uv_options[@]}"} --project "$repo_dir" \
    --locked --no-dev -- spindle run "$@"
