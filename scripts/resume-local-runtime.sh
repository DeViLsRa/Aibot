#!/usr/bin/env bash
# Resume existing local services only. No installs, keys, inference or public ports.
set -uo pipefail
umask 077
cd "$(dirname "$0")/.." || exit 1
root="${AIBOT_RUNTIME_DIR:-$HOME/.local/share/aibot-runtime}"
mkdir -p "$root/logs"
chmod 700 "$root/logs"
exec 9>"$root/logs/resume.lock"
flock -w 200 9 || { echo "PENDING: another local startup is running"; exit 1; }
health() { curl --noproxy '*' -fsS --max-time 3 "http://127.0.0.1:$1/api/health" >/dev/null 2>&1; }
start_service() {
  local service="$1" port="$2" bin="$3" i
  if health "$port"; then echo "PASS: $service already ready"; return 0; fi
  if [ ! -x "$bin" ]; then echo "PENDING: $service runtime missing"; return 1; fi
  echo "START: $service (loopback only)"
  # Child must not inherit startup lock. Logs are private and are not printed.
  nohup bash scripts/run-cloud-service.sh "$service" </dev/null >>"$root/logs/$service.log" 2>&1 9>&- &
  for ((i=0;i<90;i++)); do
    if health "$port"; then echo "PASS: $service ready"; return 0; fi
    sleep 2
  done
  echo "PENDING: $service health failed (private log under runtime/logs)"
  return 1
}
failed=0
start_service omniroute 20128 "$root/node_modules/.bin/omniroute" || failed=1
start_service memory 37777 "$root/node_modules/.bin/bun" || failed=1
if health 20128; then
  code=$(curl --noproxy '*' -s --max-time 5 -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:20128/v1/chat/completions)
  case "$code" in 401|403) echo "PASS: anonymous inference blocked";; *) echo "PENDING: anonymous request returned $code"; failed=1;; esac
fi
exit "$failed"
