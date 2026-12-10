#!/usr/bin/env bash
set -euo pipefail
umask 077
export DO_NOT_TRACK=1 DISABLE_TELEMETRY=1
export CLAUDE_MEM_TELEMETRY=false CLAUDE_MEM_AUTO_UPDATE=false
root="${AIBOT_RUNTIME_DIR:-$HOME/.local/share/aibot-runtime}"
mkdir -p "$root"
node -e 'const [a,b,c]=process.versions.node.split(".").map(Number); if (!(a===22&&(b>22||b===22&&c>=2)||a>=24&&a<27)) { console.error("Unsupported Node.js:",process.version);process.exit(1) }'
missing=()
for pkg in build-essential python3 pkg-config git curl ca-certificates; do
  if ! dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -q 'install ok installed'; then missing+=("$pkg"); fi
done
if (("${#missing[@]}")); then
  if [ "$(id -u)" -eq 0 ]; then elevated=(); else elevated=(sudo); fi
  "${elevated[@]}" apt-get update
  "${elevated[@]}" apt-get install -y --no-install-recommends "${missing[@]}"
fi
export npm_config_python="$(command -v python3)"
export CC="$(command -v gcc)" CXX="$(command -v g++)"
printf 'Build tools: '; "$CXX" --version | head -n 1
npm install --prefix "$root" --ignore-scripts --include=optional omniroute@3.8.55 claude-mem@17.3.2 bun@1.3.12
# Bun requires its own postinstall even when other package lifecycle scripts are disabled.
node "$root/node_modules/bun/install.js"
"$root/node_modules/.bin/bun" --version
if ! npm install --prefix "$root/node_modules/claude-mem/plugin" --omit=dev --foreground-scripts; then
  echo 'Claude-Mem native dependency build failed; diagnostic excerpt:' >&2
  log=$(ls -t "$HOME"/.npm/_logs/*debug* 2>/dev/null | head -n 1 || true)
  if [ -n "$log" ]; then grep -Ei 'fatal error|gyp ERR! find|not found|error:|make:|failed' "$log" | tail -25 || true; fi
  exit 1
fi
echo "Runtime packages installed under $root. Start each service separately."
