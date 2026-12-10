#!/usr/bin/env bash
set -euo pipefail
umask 077
root="${AIBOT_RUNTIME_DIR:-$HOME/.local/share/aibot-runtime}"
cd "$root"
test -f package.json
test -f package-lock.json
backup=$(mktemp -d "$root/audit-backup.XXXXXX")
cp package.json package-lock.json "$backup/"
echo "Dependency manifests backed up to $backup"
npm view dompurify@3.5.1 version
npm pkg set overrides.dompurify=3.5.1
npm install --ignore-scripts --omit=dev --include=optional
if ! ./node_modules/.bin/bun --version; then
  node node_modules/bun/install.js
  ./node_modules/.bin/bun --version
fi
npm ls dompurify --all
npm audit --omit=dev --audit-level=high
echo "PASS: npm audit found no high or critical dependency advisories"
echo "Prebuilt bundles and application-level security still require separate verification."
