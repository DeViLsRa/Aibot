#!/usr/bin/env python3
"""Verify real Codex tool calls on the explicit free route; do not print credentials or tool data."""
import getpass
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import uuid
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
if input("Confirm free-only routing and a synthetic local memory write. Type YES: ").strip() != "YES":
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
        "-c", "mcp_servers.aibot-memory.enabled=true",
        "-c", "mcp_servers.aibot-headroom.enabled=true",
        "-c", 'mcp_servers.aibot-memory.enabled_tools=["save_memory"]',
        "-c", 'mcp_servers.aibot-headroom.enabled_tools=["headroom_compress"]',
        "-m", model, "exec", "--json", "--sandbox", "read-only"]
marker = "AIBOT_SYNTHETIC_MCP_TEST_" + uuid.uuid4().hex[:12]
prompt = (
    "This is a synthetic integration test, not a real user memory. "
    "Use the MCP tool aibot-memory/save_memory to save a single synthetic record "
    "with title/content containing " + marker + " and label it test only. "
    "Do not read existing memories or files. "
    "Then use aibot-headroom/headroom_compress on synthetic text consisting of "
    "repeated INFO example lines and one FATAL synthetic marker. "
    "Do not call any other tools. After both real calls reply MCP_TEST_DONE."
)
args.append(prompt)
print("Testing actual MCP calls by Codex on synthetic data only.", flush=True)
seen = set()
expected = {("aibot-memory", "save_memory"), ("aibot-headroom", "headroom_compress")}
with tempfile.TemporaryDirectory(prefix="aibot-mcp-") as work:
    subprocess.run(["git", "init", "-q", work], check=True)
    try:
        result = subprocess.run(args, env=env, cwd=work, text=True, capture_output=True, timeout=240)
    except subprocess.TimeoutExpired:
        sys.exit("PENDING: Codex tool test timed out")
    for line in result.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        item = event.get("item") or {}
        if event.get("type") == "item.completed" and item.get("type") == "mcp_tool_call":
            pair = (item.get("server"), item.get("tool"))
            if pair in expected:
                output = item.get("result") or {}
                failed = bool(item.get("error")) or (isinstance(output, dict) and bool(output.get("isError") or output.get("is_error")))
                if item.get("status") == "completed" and not failed and item.get("result") is not None:
                    seen.add(pair)
    for server, tool in sorted(expected):
        print(("PASS" if (server, tool) in seen else "PENDING") + ": Codex MCP " + server + "/" + tool)
    print("Codex exit:", result.returncode)
    if result.returncode or seen != expected:
        # Only report recognized status codes, never raw outputs or private data.
        import re
        status = sorted(set(re.findall(r"\b(?:401|403|413|429|500|502|503|504)\b", result.stderr + result.stdout)))
        if status:
            print("HTTP/status hints:", ", ".join(status))
        sys.exit("PENDING: joint agent test not fully verified")
print("PASS: both MCP tools were called by Codex in one run.")
print("This is not automatic capture or automatic compression of every request.")
