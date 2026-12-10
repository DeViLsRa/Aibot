#!/usr/bin/env bash
# Local-only integration; no inference requests, provider credentials or public ports.
set -uo pipefail
umask 077
cd "$(dirname "$0")/.." || exit 1
root="${AIBOT_RUNTIME_DIR:-$HOME/.local/share/aibot-runtime}"
failed=0
report() { printf '%s\n' "$*"; }
fail() { report "PENDING: $*"; failed=1; }
export HEADROOM_OFFLINE=1 DO_NOT_TRACK=1 DISABLE_TELEMETRY=1
for skill in omni-mcp mem-setup headroom claude-automation-recommender task-observer; do
  if [ -s ".agents/skills/$skill/SKILL.md" ]; then report "PASS: skill $skill"; else fail "missing skill $skill"; fi
done
if curl -fsS --max-time 10 http://127.0.0.1:20128/api/health >/dev/null; then
  code=$(curl -s --max-time 10 -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:20128/v1/chat/completions)
  case "$code" in 401|403) report "PASS: OmniRoute health and anonymous POST blocked";; *) fail "OmniRoute anonymous POST returned $code";; esac
else fail "OmniRoute not reachable; start with bash scripts/run-cloud-service.sh omniroute"; fi
mem=("$root/node_modules/claude-mem/plugin/scripts/mcp-server.cjs")
mem_ok=0
if [ -f "${mem[0]}" ] && curl -fsS --max-time 10 http://127.0.0.1:37777/api/health >/dev/null; then
  mem_ok=1
  report "PASS: Claude-Mem worker reachable"
else fail "Claude-Mem not reachable; start with bash scripts/run-cloud-service.sh memory"; fi
# Isolated Headroom MCP installation, no ML models, no API credentials.
venv="$root/headroom-mcp"
headroom_ok=0
if [ ! -x "$venv/bin/headroom" ]; then
  if python3 -m venv "$venv" && "$venv/bin/python" -m pip install --disable-pip-version-check 'headroom-ai[mcp]==0.46.0'; then :; else fail "Headroom MCP installation failed"; fi
fi
if [ -x "$venv/bin/headroom" ] && "$venv/bin/python" -c 'from headroom import compress; log="\n".join("INFO step %d ok"%i for i in range(3000))+"\nFATAL disk full"; r=compress([{"role":"user","content":"What failed?"},{"role":"assistant","content":None,"tool_calls":[{"id":"c1","type":"function","function":{"name":"logs","arguments":"{}"}}]},{"role":"tool","tool_call_id":"c1","content":log}],model="gpt-4o"); print("Headroom:",r.tokens_before,"->",r.tokens_after); assert r.tokens_after<r.tokens_before and "FATAL" in str(r.messages)' && "$venv/bin/headroom" mcp serve --help >/dev/null; then
  headroom_ok=1
  report "PASS: Headroom offline compression and MCP entrypoint"
else fail "Headroom offline test or MCP entrypoint failed"; fi
# Do not overwrite existing MCP definitions.
if command -v claude >/dev/null; then
  claude --version
  if [ "$mem_ok" = 1 ]; then
    if claude mcp get aibot-memory >/dev/null 2>&1; then report "EXISTS: aibot-memory"; elif claude mcp add --scope local --transport stdio aibot-memory -- env CLAUDE_MEM_WORKER_HOST=127.0.0.1 CLAUDE_MEM_WORKER_PORT=37777 CLAUDE_MEM_DATA_DIR="$root/memory-data" CLAUDE_MEM_TELEMETRY=false CLAUDE_MEM_AUTO_UPDATE=false node "${mem[0]}"; then report "REGISTERED: Claude Code local memory"; else fail "Claude Code memory registration"; fi
  fi
  if [ "$headroom_ok" = 1 ]; then
    if claude mcp get aibot-headroom >/dev/null 2>&1; then report "EXISTS: aibot-headroom"; elif claude mcp add --scope local --transport stdio aibot-headroom -- env HEADROOM_OFFLINE=1 "$venv/bin/headroom" mcp serve; then report "REGISTERED: Claude Code local Headroom"; else fail "Claude Code Headroom registration"; fi
  fi
  report "Claude MCP status (only Aibot entries):"
  timeout 60 claude mcp list 2>/dev/null | grep -E '^aibot-(memory|headroom):' || fail "Claude MCP status not confirmed"
else fail "Claude Code CLI missing"; fi
if command -v codex >/dev/null; then
  codex --version
  report "Codex available; use official OmniRoute setup-codex after verifying free model allowlist and creating a scoped local router key."
else report "PENDING: Codex CLI not installed; no changes to Codex config."; fi
report "No model calls made. No provider or combo settings changed."
report "Notion remains canonical. MCP registration is not automatic capture or compression."
exit "$failed"
