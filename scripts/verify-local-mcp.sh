#!/usr/bin/env bash
set -uo pipefail
umask 077
cd "$(dirname "$0")/.." || exit 1
root="${AIBOT_RUNTIME_DIR:-$HOME/.local/share/aibot-runtime}"
mkdir -p "$root/logs"
chmod 700 "$root/logs"
export HEADROOM_OFFLINE=1 DO_NOT_TRACK=1 DISABLE_TELEMETRY=1
export CLAUDE_MEM_WORKER_HOST=127.0.0.1 CLAUDE_MEM_WORKER_PORT=37777
export CLAUDE_MEM_DATA_DIR="$root/memory-data"
export CLAUDE_MEM_TELEMETRY=false CLAUDE_MEM_AUTO_UPDATE=false
export CLAUDE_MEM_CHROMA_ENABLED=false CLAUDE_MEM_WORK_STATE_ENABLED=false
if command -v claude >/dev/null; then export CLAUDE_CODE_PATH="$(command -v claude)"; fi
py="$root/headroom-mcp/bin/python"
headroom="$root/headroom-mcp/bin/headroom"
mem="$root/node_modules/claude-mem/plugin/scripts/mcp-server.cjs"
fail=0
if [ ! -x "$py" ]; then echo "PENDING: run connect-local-agents.sh first"; exit 1; fi
# MCP protocol handshake and tools/list only. No model calls or memory reads.
probe() {
  local name="$1"; shift
  timeout 45 "$py" - "$name" "$@" 2>"$root/logs/mcp-$name.log" <<'PY'
import asyncio, os, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
async def main():
    name, cmd, *args = sys.argv[1:]
    params = StdioServerParameters(command=cmd,args=args,env=dict(os.environ))
    async with stdio_client(params) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize()
            result=await s.list_tools()
            names=[t.name for t in result.tools]
            if not names: raise RuntimeError("no tools")
            print(f"PASS: {name} MCP handshake, {len(names)} tools: "+", ".join(names))
asyncio.run(main())
PY
}
mem_ok=0; head_ok=0
if curl -fsS --max-time 5 http://127.0.0.1:37777/api/health >/dev/null 2>&1 && probe memory "$(command -v node)" "$mem"; then mem_ok=1; else echo "PENDING: memory MCP handshake (see private runtime log)"; fail=1; fi
if probe headroom "$headroom" mcp serve; then head_ok=1; else echo "PENDING: Headroom MCP handshake (see private runtime log)"; fail=1; fi
if command -v claude >/dev/null; then
  for name in aibot-memory aibot-headroom; do
    if timeout 15 claude mcp get "$name" >/dev/null 2>&1; then echo "PASS: Claude Code registration $name"; else echo "PENDING: Claude Code registration $name"; fail=1; fi
  done
fi
# Install Codex in an isolated directory, not overwriting existing user settings.
codex="$(command -v codex || true)"
if [ -z "$codex" ]; then
  codex="$root/codex-cli/node_modules/.bin/codex"
  if [ ! -x "$codex" ]; then
    echo "INSTALL: official Codex CLI"
    if ! npm install --prefix "$root/codex-cli" --no-fund --no-audit @openai/codex@latest; then echo "PENDING: Codex install failed"; exit 1; fi
  fi
fi
if ! "$codex" --version; then echo "PENDING: Codex CLI"; exit 1; fi
export CODEX_HOME="$root/codex-home"
mkdir -p "$CODEX_HOME"
chmod 700 "$CODEX_HOME"
register() {
  local name="$1"; shift
  if "$codex" mcp get "$name" >/dev/null 2>&1; then echo "EXISTS: Codex $name"; return 0; fi
  if "$codex" mcp add "$name" -- "$@" >"$root/logs/codex-$name.log" 2>&1 && "$codex" mcp get "$name" >/dev/null 2>&1; then echo "REGISTERED: Codex $name"; else echo "PENDING: Codex $name"; return 1; fi
}
if [ "$mem_ok" = 1 ]; then register aibot-memory env CLAUDE_MEM_WORKER_HOST=127.0.0.1 CLAUDE_MEM_WORKER_PORT=37777 CLAUDE_MEM_DATA_DIR="$root/memory-data" CLAUDE_MEM_TELEMETRY=false CLAUDE_MEM_AUTO_UPDATE=false CLAUDE_MEM_CHROMA_ENABLED=false CLAUDE_MEM_WORK_STATE_ENABLED=false node "$mem" || fail=1; fi
if [ "$head_ok" = 1 ]; then register aibot-headroom env HEADROOM_OFFLINE=1 "$headroom" mcp serve || fail=1; fi
echo "Codex isolated profile: $CODEX_HOME"
echo "No inference calls, no provider changes, no public ports. ChatGPT integration not verified."
exit "$fail"
