#!/usr/bin/env bash
# Send one chat completion to OCS Intelligence or the private Rig 2 API.
#
#   ./scripts/request.sh
#   ./scripts/request.sh "Explain recursion in one sentence."
#   ./scripts/request.sh -m qwen3.8:27b "Name two sorting algorithms."
#   ./scripts/request.sh --rig2 --stream --reasoning-effort low "Review this edge case."
#   Add --thinking-budget N to cap the hidden reasoning on Rig 2.

set -euo pipefail

MODEL=""
STREAM=false
MAX_TOKENS=512
RIG2=false
REASONING=""
THINKING_BUDGET=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    -m|--model)
      MODEL="$2"
      shift 2
      ;;
    -n|--max-tokens)
      MAX_TOKENS="$2"
      shift 2
      ;;
    --stream)
      STREAM=true
      shift
      ;;
    --rig2)
      RIG2=true
      shift
      ;;
    --reasoning-effort)
      case "${2:-}" in
        none|low|medium|xhigh) REASONING="$2" ;;
        *)
          echo "Choose a reasoning effort of none, low, medium, or xhigh." >&2
          exit 2
          ;;
      esac
      shift 2
      ;;
    --thinking-budget)
      if [[ ! "${2:-}" =~ ^[0-9]+$ ]]; then
        echo "Choose a nonnegative thinking-token budget." >&2
        exit 2
      fi
      THINKING_BUDGET="$2"
      shift 2
      ;;
    -h|--help)
      sed -n '2,8p' "$0"
      exit 0
      ;;
    --)
      shift
      break
      ;;
    -*)
      echo "Unknown flag: $1" >&2
      exit 2
      ;;
    *)
      break
      ;;
  esac
done

if [[ -n "$THINKING_BUDGET" ]]; then
  if [[ "$RIG2" != true || -z "$REASONING" || "$REASONING" == none ]]; then
    echo "--thinking-budget requires --rig2 and an enabled reasoning effort." >&2
    exit 2
  fi
  python3 -c '
import sys
if int(sys.argv[1]) >= int(sys.argv[2]):
    sys.exit("Choose a thinking budget below --max-tokens to leave room for the answer.")
' "$THINKING_BUDGET" "$MAX_TOKENS"
fi

PROMPT="${*:-Say hello in one short sentence.}"
CURL_OPTIONS=(-sS)
HEADERS=(-H "Content-Type: application/json")
if [[ "$RIG2" == true ]]; then
  BASE_URL="http://127.0.0.1:18080/v1"
  CURL_OPTIONS+=(--noproxy '*' --fail-with-body)
  if [[ -z "$MODEL" ]]; then
    MODEL_LIST="$(curl "${CURL_OPTIONS[@]}" "$BASE_URL/models")"
    MODEL="$(python3 -c '
import json, sys
models = json.load(sys.stdin)["data"]
if len(models) != 1:
    sys.exit("Specify a Rig 2 model with --model.")
print(models[0]["id"])
' <<< "$MODEL_LIST")"
  fi
else
  if [[ -n "$REASONING" ]]; then
    echo "--reasoning-effort requires --rig2." >&2
    exit 2
  fi
  ROOT="$(cd "$(dirname "$0")/.." && pwd)"
  if [[ -f "$ROOT/.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$ROOT/.env"
    set +a
  fi
  : "${OCS_BASE_URL:=https://ai.opencodingsociety.com/v1}"
  : "${OCS_API_KEY:?Set OCS_API_KEY in .env (see .env.example)}"
  BASE_URL="${OCS_BASE_URL%/}"
  MODEL="${MODEL:-bonsai2.5:27b}"
  HEADERS+=(-H "Authorization: Bearer $OCS_API_KEY")
fi
if [[ "$STREAM" == true ]]; then
  CURL_OPTIONS+=(-N)
fi

BODY=$(python3 -c 'import json,sys; body = {
  "model": sys.argv[1],
  "stream": sys.argv[2] == "true",
  "max_tokens": int(sys.argv[3]),
  "messages": [{"role": "user", "content": sys.argv[4]}],
}
if sys.argv[5]:
    body["reasoning_effort"] = sys.argv[5]
if sys.argv[6]:
    body["thinking_budget_tokens"] = int(sys.argv[6])
print(json.dumps(body))' "$MODEL" "$STREAM" "$MAX_TOKENS" "$PROMPT" "$REASONING" "$THINKING_BUDGET")

curl "${CURL_OPTIONS[@]}" "$BASE_URL/chat/completions" "${HEADERS[@]}" -d "$BODY"
echo
