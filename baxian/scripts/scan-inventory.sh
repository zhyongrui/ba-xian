#!/usr/bin/env bash
# 八仙：机器级 Agent / 模型粗扫（不打印密钥）
set -euo pipefail

echo "# Baxian inventory scan"
echo "time: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo

scan_bin() {
  local name="$1"
  if command -v "$name" >/dev/null 2>&1; then
    echo "binary.$name: $(command -v "$name")"
    "$name" --version 2>/dev/null | head -n 1 | sed "s/^/version.$name: /" || true
  else
    echo "binary.$name: missing"
  fi
}

echo "## Runtimes"
scan_bin claude
scan_bin codex
scan_bin grok
scan_bin agent
scan_bin cursor
scan_bin gemini
scan_bin opencode
scan_bin qwen
scan_bin kimi
echo

echo "## Cast layer (JSON)"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if command -v python3 >/dev/null 2>&1; then
  python3 "$SCRIPT_DIR/cast-invoke.py" scan 2>/dev/null || echo "cast.scan: unavailable"
else
  echo "cast.scan: python3 missing"
fi
echo

echo "## Claude Code hints (no secrets)"
if [[ -f "$HOME/.claude/settings.json" ]]; then
  python3 - <<'PY'
import json
from pathlib import Path
d=json.loads(Path.home().joinpath('.claude/settings.json').read_text())
env=d.get('env',{})
print('claude.model:', d.get('model'))
for k in ['ANTHROPIC_DEFAULT_HAIKU_MODEL','ANTHROPIC_DEFAULT_SONNET_MODEL','ANTHROPIC_DEFAULT_OPUS_MODEL','ANTHROPIC_MODEL']:
    if k in env: print(f'claude.env.{k}:', env[k])
print('claude.has_ANTHROPIC_BASE_URL_in_settings:', 'ANTHROPIC_BASE_URL' in env)
PY
else
  echo "claude.settings: missing"
fi
# shell env presence only
if [[ -n "${ANTHROPIC_BASE_URL:-}" ]]; then
  echo "shell.ANTHROPIC_BASE_URL: set"
else
  echo "shell.ANTHROPIC_BASE_URL: unset"
fi
echo

echo "## Codex hints (no secrets)"
if [[ -f "$HOME/.codex/config.toml" ]]; then
  python3 - <<'PY'
from pathlib import Path
for line in Path.home().joinpath('.codex/config.toml').read_text().splitlines():
    s=line.strip()
    if not s or s.startswith('#'):
        continue
    low=s.lower()
    if any(x in low for x in ['token','api_key','key =','secret','password','authorization']):
        continue
    if s.startswith('model') or s.startswith('[model') or 'model_provider' in s or s.startswith('model_reasoning'):
        print('codex:', s)
PY
else
  echo "codex.config: missing"
fi
if [[ -f "$HOME/.codex/models_cache.json" ]]; then
  python3 - <<'PY'
import json,re
from pathlib import Path
text=Path.home().joinpath('.codex/models_cache.json').read_text()
# pull likely model ids only
ids=sorted(set(re.findall(r'\b(?:gpt-[a-z0-9.-]+|o[0-9](?:-[a-z0-9.-]+)?)\b', text, flags=re.I)))
print('codex.models_cache_sample:', ', '.join(ids[:40]) + (' ...' if len(ids)>40 else ''))
print('codex.models_cache_count_est:', len(ids))
PY
else
  echo "codex.models_cache: missing"
fi
echo

echo "## Grok CLI models (if available)"
if command -v grok >/dev/null 2>&1; then
  grok models 2>/dev/null | head -n 40 || echo "grok.models: unavailable_or_auth_required"
else
  echo "grok: missing"
fi
echo

echo "## Existing Baxian DB"
for f in agents models combos; do
  p="$HOME/.baxian/$f.json"
  if [[ -f "$p" ]]; then
    python3 - <<PY
import json
from pathlib import Path
p=Path.home()/'.baxian'/'$f.json'
d=json.loads(p.read_text())
if isinstance(d, dict):
  for k,v in d.items():
    if isinstance(v, list):
      print(f'baxian.$f.{k}_count:', len(v))
print('baxian.$f: present')
PY
  else
    echo "baxian.$f: missing"
  fi
done

echo
echo "## Note"
echo "This scan is machine-wide. Do NOT limit inventory to the current host model picker only."
echo "Ask the user to add any other agents/CLIs not listed above."
