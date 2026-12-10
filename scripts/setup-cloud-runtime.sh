#!/usr/bin/env bash
set -euo pipefail
umask 077
export DO_NOT_TRACK=1 DISABLE_TELEMETRY=1
export CLAUDE_MEM_TELEMETRY=false CLAUDE_MEM_AUTO_UPDATE=false
root="${AIBOT_RUNTIME_DIR:-$HOME/.local/share/aibot-runtime}"
mkdir -p "$root"
npm install --prefix "$root" --ignore-scripts --include=optional omniroute@3.8.55 claude-mem@17.3.2 bun@1.3.12
npm install --prefix "$root/node_modules/claude-mem/plugin" --omit=dev
echo "Runtime packages installed under $root. Start each service separately."
