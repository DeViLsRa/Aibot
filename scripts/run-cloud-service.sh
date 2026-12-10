#!/usr/bin/env bash
set -euo pipefail
umask 077
export DO_NOT_TRACK=1 DISABLE_TELEMETRY=1
root="${AIBOT_RUNTIME_DIR:-$HOME/.local/share/aibot-runtime}"
case "${1:-}" in
  omniroute)
    exec "$root/node_modules/.bin/omniroute"
    ;;
  memory)
    export CLAUDE_MEM_WORKER_HOST=127.0.0.1 CLAUDE_MEM_WORKER_PORT=37777
    export CLAUDE_MEM_TELEMETRY=false CLAUDE_MEM_AUTO_UPDATE=false
    export CLAUDE_MEM_CHROMA_ENABLED=false CLAUDE_MEM_WORK_STATE_ENABLED=false
    export CLAUDE_MEM_DATA_DIR="$root/memory-data"
    mkdir -p "$CLAUDE_MEM_DATA_DIR"
    cd "$root/node_modules/claude-mem"
    exec "$root/node_modules/.bin/bun" plugin/scripts/worker-service.cjs --daemon
    ;;
  *) echo "Usage: bash scripts/run-cloud-service.sh {omniroute|memory}" >&2; exit 2 ;;
esac
