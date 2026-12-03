#!/usr/bin/env bash
set -euo pipefail

runtime_user=foundry-coder
runtime_root=/opt/foundry-codex
runtime_version=0.155.1
runtime_scripts="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

if ! id "$runtime_user" >/dev/null 2>&1; then
  sudo useradd --create-home --shell /bin/bash "$runtime_user"
fi
if ! command -v setfacl >/dev/null 2>&1; then
  sudo apt-get update -qq
  sudo apt-get install -y --no-install-recommends acl
fi
sudo "$(command -v npm)" install --no-audit --no-fund --prefix "$runtime_root" "@openai/codex@$runtime_version"
sudo install -m 644 "$runtime_scripts/agent-result.schema.json" "$runtime_root/agent-result.schema.json"
catalog_staging="$(mktemp)"
trap 'rm -f "$catalog_staging"' EXIT
python "$runtime_scripts/codex_catalog.py" \
  --deployment "${FOUNDRY_CODEX_DEPLOYMENT:-story-coder-codex}" --output "$catalog_staging"
sudo install -m 644 "$catalog_staging" "$runtime_root/model-catalog.json"

{
  printf 'STORY_CODEX_BIN=%s\n' "$runtime_root/node_modules/.bin/codex"
  printf 'STORY_CODEX_USER=%s\n' "$runtime_user"
  printf 'STORY_CODEX_SCHEMA=%s\n' "$runtime_root/agent-result.schema.json"
  printf 'STORY_CODEX_CATALOG=%s\n' "$runtime_root/model-catalog.json"
} >> "$GITHUB_ENV"
