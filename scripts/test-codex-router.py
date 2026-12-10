#!/usr/bin/env python3
"""One explicit free OpenRouter inference via local Codex. Never store or print the key."""
import getpass
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request
import urllib.error

root = Path(os.environ.get("AIBOT_RUNTIME_DIR", str(Path.home() / ".local/share/aibot-runtime")))
codex = root / "codex-cli/node_modules/.bin/codex"
if not codex.is_file():
    sys.exit("PENDING: Codex CLI not found")
# A stopped Codespace must be recovered before asking for credentials.
workspace = Path(__file__).resolve().parent.parent
if subprocess.run(["bash", str(workspace / "scripts/resume-local-runtime.sh")], cwd=workspace).returncode:
    sys.exit("PENDING: local runtime not ready; no key or inference requested")
key = getpass.getpass("OmniRoute API key: ").strip()
if not key:
    sys.exit("PENDING: empty key")
try:
    req = urllib.request.Request("http://127.0.0.1:20128/v1/models", headers={"Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=20) as response:
        catalog = json.load(response)
        print("PASS: model catalog HTTP", response.status, flush=True)
except urllib.error.HTTPError as exc:
    sys.exit(f"PENDING: catalog HTTP {exc.code}")
except (OSError, ValueError) as exc:
    sys.exit(f"PENDING: catalog {type(exc).__name__}")
ids = [m["id"] for m in catalog.get("data", []) if isinstance(m.get("id"), str)]
# Use an explicitly zero-price OpenRouter route, never Auto or arbitrary combos.
router_ids = {"openrouter/free", "openrouter/openrouter/free", "or/openrouter/free", "or/free"}
candidates = [m for m in ids if m.lower() in router_ids]
if not candidates:
    print("PENDING: free router is not visible to this API key.")
    print("Enable OpenRouter's openrouter/free model on Codex-Free, not Auto.")
    print("Other explicit free OpenRouter catalog IDs:", ", ".join(m for m in ids if m.lower().split("/")[0] in ("or", "openrouter") and m.lower().endswith(":free")) or "none")
    sys.exit(1)
model = candidates[0]
print("Selected:", model, flush=True)
if input("Confirm free-only OpenRouter routing, no paid fallback or forced model. Type YES: ").strip() != "YES":
    sys.exit("No inference requested")
env = dict(os.environ, OMNIROUTE_API_KEY=key, CODEX_HOME=str(root / "codex-home"))
args = [str(codex), "-c", 'model_provider="omniroute"',
        "-c", 'model_providers.omniroute.name="OmniRoute"',
        "-c", 'model_providers.omniroute.base_url="http://127.0.0.1:20128/v1"',
        "-c", 'model_providers.omniroute.env_key="OMNIROUTE_API_KEY"',
        "-c", 'model_providers.omniroute.wire_api="responses"',
        "-c", 'model_providers.omniroute.requires_openai_auth=false',
        "-c", "model_providers.omniroute.request_max_retries=0",
        "-c", "model_providers.omniroute.stream_max_retries=0",
        "-c", "mcp_servers.aibot-memory.enabled=false",
        "-c", "mcp_servers.aibot-headroom.enabled=false",
        "-m", model, "exec", "--sandbox", "read-only",
        "Reply only: CONNECTION_OK. Do not use tools."]
print("Minimal routing test: project skills and both MCP servers excluded for this invocation only.", flush=True)
with tempfile.TemporaryDirectory(prefix="aibot-route-") as work:
    subprocess.run(["git", "init", "-q", work], check=True)
    result = subprocess.run(args, env=env, cwd=work)
sys.exit(result.returncode)
