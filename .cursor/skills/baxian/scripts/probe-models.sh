#!/usr/bin/env bash
# 八仙：对给定运行时的模型做极简连通性探测（不打印密钥）
# 用法：
#   bash probe-models.sh claude_code model1 model2 ...
#   bash probe-models.sh codex model1 ...
#   bash probe-models.sh grok_cli model1 ...
set -euo pipefail

RUNTIME="${1:-}"
shift || true
PROMPT="${BAXIAN_PROBE_PROMPT:-只回复OK}"
TIMEOUT_SECS="${BAXIAN_PROBE_TIMEOUT:-45}"

if [[ -z "$RUNTIME" || $# -lt 1 ]]; then
  echo "usage: $0 <claude_code|codex|grok_cli> <model> [model...]" >&2
  exit 2
fi

run_one() {
  local model="$1"
  local out ec
  local tmp
  tmp="$(mktemp)"
  set +e
  case "$RUNTIME" in
    claude_code)
      command -v claude >/dev/null || { echo "model=$model status=missing_binary"; return; }
      # shellcheck disable=SC2086
      perl -e "alarm $TIMEOUT_SECS; exec @ARGV" claude -p "$PROMPT" --model "$model" --output-format text >"$tmp" 2>&1
      ec=$?
      ;;
    codex)
      command -v codex >/dev/null || { echo "model=$model status=missing_binary"; return; }
      perl -e "alarm $TIMEOUT_SECS; exec @ARGV" codex exec -m "$model" --ephemeral --skip-git-repo-check -s read-only -c 'approval_policy="never"' "$PROMPT" >"$tmp" 2>&1
      ec=$?
      ;;
    grok_cli)
      command -v grok >/dev/null || { echo "model=$model status=missing_binary"; return; }
      perl -e "alarm $TIMEOUT_SECS; exec @ARGV" grok -p "$PROMPT" -m "$model" --no-auto-update >"$tmp" 2>&1
      ec=$?
      ;;
    *)
      echo "model=$model status=unsupported_runtime runtime=$RUNTIME"
      return
      ;;
  esac
  set -e

  out="$(tr '\n' ' ' <"$tmp" | sed 's/  */ /g' | cut -c1-240)"
  rm -f "$tmp"

  if echo "$out" | rg -qi '429|rate limit|使用上限|quota'; then
    echo "model=$model status=rate_limited exit=$ec snippet=$(printf '%s' "$out" | tr '|' '/')"
    return
  fi
  if echo "$out" | rg -qi 'not signed in|unauthorized|401|auth|登录|authentication'; then
    echo "model=$model status=auth_failed exit=$ec snippet=$(printf '%s' "$out" | tr '|' '/')"
    return
  fi
  if [[ $ec -eq 0 ]] && [[ -n "$(echo "$out" | tr -d '[:space:]')" ]]; then
    # treat alarm/timeout as fail if perl killed
    if echo "$out" | rg -qi 'alarm|timed out|timeout'; then
      echo "model=$model status=timeout exit=$ec snippet=$(printf '%s' "$out" | tr '|' '/')"
      return
    fi
    echo "model=$model status=pass exit=$ec"
    return
  fi
  if [[ $ec -142 || $ec -9 ]]; then
    echo "model=$model status=timeout exit=$ec"
    return
  fi
  echo "model=$model status=fail exit=$ec snippet=$(printf '%s' "$out" | tr '|' '/')"
}

echo "# Baxian model probe runtime=$RUNTIME"
for m in "$@"; do
  run_one "$m"
done
