#!/usr/bin/env bash
set -euo pipefail
umask 077
# Linux x86_64 CPU only; run inside approved private runtime. No keys, no services.
test "$(uname -s)" = Linux && test "$(uname -m)" = x86_64 || { echo 'Unsupported platform'; exit 1; }
root="${1:-$PWD/aibot-free-runtime}"
mkdir -p "$root"
cd "$root"
fetch() {
  local url="$1" name="$2" sha="$3"
  if [[ -f "$name" ]] && printf '%s  %s\n' "$sha" "$name" | sha256sum -c --status; then return; fi
  curl -fLsS --max-time 600 "$url" -o "$name.part"
  printf '%s  %s\n' "$sha" "$name.part" | sha256sum -c
  mv "$name.part" "$name"
}
fetch 'https://github.com/ggml-org/llama.cpp/releases/download/b5215/llama-b5215-bin-ubuntu-x64.zip' llama.zip 7fc7073a02b5a39e3fd6d4581ee9f4af2b6fa7577cc57f8b98ed9d0918838d47
fetch 'https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/f86cb2c1fa58255f8052cc32aeede1b7482d4361/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf' coder.gguf cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046
unzip -tq llama.zip
unzip -oq llama.zip -d runtime
LD_LIBRARY_PATH="$PWD/runtime/build/bin" runtime/build/bin/llama-cli --version
printf 'Installed local CPU runtime in %s\n' "$PWD"
