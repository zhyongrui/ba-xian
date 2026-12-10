#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/baxian"

DESTS=(
  "$HOME/.agents/skills/baxian"
  "$HOME/.cursor/skills/baxian"
  "$HOME/.grok/skills/baxian"
  "$ROOT/.cursor/skills/baxian"
  "$ROOT/.agents/skills/baxian"
  "$ROOT/.grok/skills/baxian"
)

for d in "${DESTS[@]}"; do
  mkdir -p "$(dirname "$d")"
  rm -rf "$d"
  cp -R "$SRC" "$d"
  chmod +x "$d"/scripts/*.py "$d"/scripts/*.sh 2>/dev/null || true
  echo "installed -> $d"
done

mkdir -p "$HOME/.baxian" "$HOME/.baxian/scenes"
for f in agents models combos capabilities pricing task_history shared_knowledge; do
  if [[ ! -f "$HOME/.baxian/$f.json" ]]; then
    cp "$SRC/data/$f.json" "$HOME/.baxian/$f.json"
    echo "seeded ~/.baxian/$f.json"
  fi
done

echo "Done. In Grok Build, invoke with /baxian or mention 八仙."
