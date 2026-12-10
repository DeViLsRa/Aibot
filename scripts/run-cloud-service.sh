#!/usr/bin/env bash
set -euo pipefail
umask 077
export DO_NOT_TRACK=1 DISABLE_TELEMETRY=1
root="${AIBOT_RUNTIME_DIR:-$HOME/.local/share/aibot-runtime}"
case "${1:-}" in
  omniroute)
    export REQUIRE_API_KEY=true OMNIROUTE_SERVER_HOST=127.0.0.1
    exec "$root/node_modules/.bin/omniroute" serve --log
    ;;
  memory)
    export CLAUDE_MEM_WORKER_HOST=127.0.0.1 CLAUDE_MEM_WORKER_PORT=37777
    export CLAUDE_MEM_TELEMETRY=false CLAUDE_MEM_AUTO_UPDATE=false
    export CLAUDE_MEM_CHROMA_ENABLED=false CLAUDE_MEM_WORK_STATE_ENABLED=false
    export CLAUDE_MEM_DATA_DIR="$root/memory-data"
    if command -v claude >/dev/null 2>&1; then export CLAUDE_CODE_PATH="$(command -v claude)"; fi
    mkdir -p "$CLAUDE_MEM_DATA_DIR"
    cd "$root/node_modules/claude-mem"
    exec "$root/node_modules/.bin/bun" plugin/scripts/worker-service.cjs --daemon
    ;;
  *) echo "Usage: bash scripts/run-cloud-service.sh {omniroute|memory}" >&2; exit 2 ;;
esac
