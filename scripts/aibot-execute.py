#!/usr/bin/env python3
"""Private one-shot executor. JSON on stdin/stdout; never pass user content in CLI args.
Run inside an authorized private runtime, not public CI with real user data.
No HTTP listener, remote URL input, arbitrary tool names or shell execution.
"""
import asyncio
import json
import os
from pathlib import Path
import sys
import urllib.request
import urllib.error

ROOT = Path(os.environ.get("AIBOT_RUNTIME_DIR", str(Path.home() / ".local/share/aibot-runtime")))
LIMIT = 256_000
FREE_MODELS = {"openrouter/openrouter/free", "or/openrouter/free", "openrouter/free", "or/free"}


def read_request():
    data = sys.stdin.buffer.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("request too large")
    obj = json.loads(data)
    if not isinstance(obj, dict):
        raise ValueError("object required")
    return obj


def string(obj, field, limit, optional=False):
    value = obj.get(field, "" if optional else None)
    if not isinstance(value, str) or len(value) > limit or (not optional and not value.strip()):
        raise ValueError("invalid " + field)
    return value


async def mcp_call(service, name, arguments):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    # Do not propagate model credentials to child tools.
    env = {k: v for k, v in os.environ.items() if k in
           {"PATH", "HOME", "USER", "LANG", "LC_ALL", "TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "LD_LIBRARY_PATH"}}
    env.update(HEADROOM_OFFLINE="1", DO_NOT_TRACK="1", DISABLE_TELEMETRY="1",
               CLAUDE_MEM_RUNTIME="worker", CLAUDE_MEM_WORKER_HOST="127.0.0.1",
               CLAUDE_MEM_WORKER_PORT="37777", CLAUDE_MEM_TELEMETRY="false",
               CLAUDE_MEM_AUTO_UPDATE="false", CLAUDE_MEM_CHROMA_ENABLED="false",
               CLAUDE_MEM_WORK_STATE_ENABLED="false",
               CLAUDE_MEM_DATA_DIR=os.environ.get("CLAUDE_MEM_DATA_DIR", str(ROOT / "memory-data")))
    if service == "headroom":
        command = os.environ.get("HEADROOM_BIN", str(ROOT / "headroom-mcp/bin/headroom"))
        args = ["mcp", "serve"]
    elif service == "memory":
        base = Path(os.environ.get("CMEM_ROOT", str(ROOT / "node_modules/claude-mem")))
        command = "node"
        args = [str(base / "plugin/scripts/mcp-server.cjs")]
    else:
        raise ValueError("unsupported service")
    params = StdioServerParameters(command=command, args=args, env=env)
    async with asyncio.timeout(90):
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                available = {t.name for t in (await session.list_tools()).tools}
                if name not in available:
                    raise RuntimeError("tool not available")
                result = await session.call_tool(name, arguments)
                if getattr(result, "is_error", getattr(result, "isError", False)):
                    raise RuntimeError("MCP returned an error")
                parts = [p.text for p in result.content if p.type == "text"]
                if not parts:
                    raise RuntimeError("no text result")
                output = "\n".join(parts)
                try:
                    parsed = json.loads(output)
                except ValueError:
                    parsed = output
                if isinstance(parsed, dict) and (parsed.get("error") or parsed.get("success") is False):
                    raise RuntimeError("tool reported failure")
                return parsed


def route(obj):
    # No live inference unless the private operator has verified free-only routing.
    if os.environ.get("AIBOT_FREE_ROUTE_CONFIRMED") != "YES":
        raise PermissionError("free-only route not confirmed")
    model = os.environ.get("AIBOT_FREE_MODEL", "")
    if model not in FREE_MODELS:
        raise PermissionError("explicit free router required")
    key = os.environ.get("OMNIROUTE_API_KEY")
    if not key:
        raise PermissionError("local OmniRoute credential missing")
    prompt = string(obj, "prompt", 32000)
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}],
                       "max_tokens": 512, "stream": False}).encode()
    request = urllib.request.Request("http://127.0.0.1:20128/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}, method="POST")
    # Local loopback only, never send credentials through a proxy or redirect.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=60) as response:
            raw = response.read(LIMIT + 1)
    except urllib.error.HTTPError as error:
        raise RuntimeError("OmniRoute HTTP " + str(error.code)) from None
    if len(raw) > LIMIT:
        raise RuntimeError("response too large")
    result = json.loads(raw)
    if not result.get("choices"):
        raise RuntimeError("no completion returned")
    return {"model": result.get("model"), "answer": result["choices"][0]["message"].get("content"),
            "usage": result.get("usage"), "billing_independently_verified": False}


async def execute(obj):
    op = obj.get("operation")
    if op == "compress":
        result = await mcp_call("headroom", "headroom_compress", {"content": string(obj, "content", 200000)})
        if not isinstance(result, dict) or "compressed" not in result:
            raise RuntimeError("unexpected Headroom result")
        return result
    if op == "search_memory":
        return await mcp_call("memory", "search", {"query": string(obj, "query", 500),
            "project": string(obj, "project", 120), "limit": 5, "type": "observations"})
    if op == "save_memory":
        if os.environ.get("AIBOT_ALLOW_MEMORY_WRITE") != "YES":
            raise PermissionError("memory write not enabled")
        return await mcp_call("memory", "save_memory",
            {"text": string(obj, "text", 12000), "title": string(obj, "title", 200),
             "project": string(obj, "project", 120)})
    if op == "infer_free":
        return await asyncio.to_thread(route, obj)
    raise ValueError("unsupported operation")


if __name__ == "__main__":
    try:
        obj = read_request()
        result = asyncio.run(execute(obj))
        print(json.dumps({"ok": True, "operation": obj["operation"], "result": result}, ensure_ascii=False))
    except Exception as error:
        # Do not echo exception payloads, keys, input or model output to logs.
        message = str(error) if isinstance(error, (ValueError, PermissionError)) and str(error) in {
            "request too large", "object required", "unsupported operation", "free-only route not confirmed",
            "explicit free router required", "local OmniRoute credential missing", "memory write not enabled"} else type(error).__name__
        print(json.dumps({"ok": False, "error": message}))
        sys.exit(1)
