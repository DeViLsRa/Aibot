#!/usr/bin/env python3
"""Opt-in external text inference, local fallback. Never changes ChatGPT's model."""
import argparse, json, os, pathlib, re, subprocess, sys, tempfile
import urllib.request, urllib.error

MODEL = "openrouter/free"
LOCAL_MODEL = "Qwen2.5-Coder-1.5B-Instruct-Q4_K_M"
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
MAX_INPUT = 6000
MAX_OUTPUT = 256

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def request_body(prompt):
    return {"model": MODEL, "messages":[{"role":"user","content":prompt}],
            "max_tokens":MAX_OUTPUT, "stream":False,
            "provider":{"max_price":{"prompt":0,"completion":0,"request":0},"data_collection":"deny"}}

def remote(prompt, key):
    req = urllib.request.Request(ENDPOINT, data=json.dumps(request_body(prompt)).encode(),
        headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},method="POST")
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(req,timeout=30) as r:
            raw = r.read(512001)
        if len(raw)>512000: return None, "response_too_large"
        obj=json.loads(raw)
        if obj.get("error"): return None, "provider_error"
        usage=obj.get("usage") or {}
        if usage.get("cost") is not None and float(usage["cost"]) != 0:
            return None, "unexpected_cost_stop"
        answer=obj["choices"][0]["message"]["content"]
        if not isinstance(answer,str) or not answer.strip(): return None,"empty_response"
        return {"route":"openrouter/free","model":obj.get("model"),"answer":answer,"reported_cost":usage.get("cost")},"ok"
    except urllib.error.HTTPError as e:
        return None, f"http_{e.code}"
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None,"unavailable"

def local(prompt, root):
    root=pathlib.Path(root).resolve()
    exe=root/"runtime/build/bin/llama-cli"
    model=root/"coder.gguf"
    if not exe.is_file() or not model.is_file(): raise RuntimeError("local_runtime_unavailable")
    env={k:v for k,v in os.environ.items() if k in {"PATH","HOME","LANG","LC_ALL","TMPDIR"}}
    env["LD_LIBRARY_PATH"]=str(exe.parent)
    with tempfile.TemporaryDirectory(prefix="aibot-free-") as temp:
        p=pathlib.Path(temp)/"input.txt"
        p.write_text(prompt,encoding="utf-8")
        proc=subprocess.run([str(exe),"-m",str(model),"-f",str(p),"-cnv","-st","--no-display-prompt",
             "-n",str(MAX_OUTPUT),"-c","4096","-t","4","--temp","0","--no-warmup"],
             env=env,capture_output=True,text=True,timeout=100)
    if proc.returncode: raise RuntimeError("local_inference_failed")
    answer=proc.stdout.replace("[end of text]","").strip()
    if not answer: raise RuntimeError("local_empty_response")
    return {"route":"local","model":LOCAL_MODEL,"answer":answer,"api_cost":0}

def route(prompt, allow_external=False, key=None, root=None, remote_impl=remote, local_impl=local):
    if not isinstance(prompt,str) or not prompt.strip() or len(prompt.encode("utf-8"))>MAX_INPUT:
        raise ValueError("invalid_or_oversized_text")
    reason="local_only"
    if allow_external and key:
        result,reason=remote_impl(prompt,key)
        if result is not None: return result
        if reason=="unexpected_cost_stop": raise RuntimeError(reason)
    elif allow_external: reason="credential_missing"
    # Exactly one remote attempt, no account rotation or paid models.
    result=local_impl(prompt,root)
    return dict(result,fallback_reason=reason)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--runtime",default=os.environ.get("AIBOT_FREE_RUNTIME",str(pathlib.Path(__file__).parent)))
    p.add_argument("--allow-external",action="store_true",help="Only with authorization for this exact text and confirmed free route.")
    args=p.parse_args()
    try:
        prompt=sys.stdin.buffer.read(MAX_INPUT+1).decode("utf-8")
        output=route(prompt,args.allow_external,os.environ.get("OPENROUTER_API_KEY"),args.runtime)
        print(json.dumps(output,ensure_ascii=False))
    except (RuntimeError,ValueError,subprocess.TimeoutExpired,OSError) as error:
        print(json.dumps({"ok":False,"error":str(error) if isinstance(error,(RuntimeError,ValueError)) else type(error).__name__}))
        return 1
    return 0
if __name__=="__main__": sys.exit(main())
