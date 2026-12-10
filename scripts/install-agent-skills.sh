#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export CI=true
export DISABLE_TELEMETRY=1
export SKILLS_NO_TELEMETRY=1
failed=0
install_skill() {
  local source="$1" name="$2"
  echo ":: Installing $name from $source"
  if ! npx --yes skills add "$source" --skill "$name" --agent codex --yes; then
    echo ":: Installation failed: $name" >&2
    failed=1
  fi
}
install_skill cheaper-inference/OmniRoute omni-mcp
install_skill thedotmack/claude-mem mem-setup
install_skill headroomlabs-ai/headroom headroom
install_skill anthropics/claude-plugins-official claude-automation-recommender
install_skill rebelytics/one-skill-to-rule-them-all task-observer
npx --yes skills list --agent codex || failed=1
for skill in omni-mcp mem-setup headroom claude-automation-recommender task-observer; do
  if [[ ! -s ".agents/skills/$skill/SKILL.md" ]]; then
    echo ":: Missing .agents/skills/$skill/SKILL.md" >&2
    failed=1
  fi
done
exit "$failed"
