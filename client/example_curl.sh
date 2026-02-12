#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-}"
API_KEY="${API_KEY:-}"
MODEL="${MODEL:-llama3.2:3b}"
PROMPT="${PROMPT:-Say hello in one short sentence.}"

usage() {
  cat <<'EOF'
Usage:
  BASE_URL="https://your-tunnel.trycloudflare.com" \
  API_KEY="sk-your-key-here" \
  bash client/example_curl.sh

Optional variables:
  MODEL=llama3.2:3b
  PROMPT="Say hello"
EOF
}

if [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
  usage
  exit 0
fi

if [ -z "${BASE_URL}" ] || [ -z "${API_KEY}" ]; then
  usage
  exit 1
fi

api_base="${BASE_URL%/}"
if [[ "${api_base}" != */v1 ]]; then
  api_base="${api_base}/v1"
fi

echo "[example-curl] non-stream chat completion"
curl -sS \
  -H "Authorization: Bearer ${API_KEY}" \
  -H "Content-Type: application/json" \
  -X POST "${api_base}/chat/completions" \
  -d "{\"model\":\"${MODEL}\",\"messages\":[{\"role\":\"user\",\"content\":\"${PROMPT}\"}]}"
echo

echo "[example-curl] streaming chat completion"
curl -sS \
  -H "Authorization: Bearer ${API_KEY}" \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -X POST "${api_base}/chat/completions" \
  -d "{\"model\":\"${MODEL}\",\"stream\":true,\"messages\":[{\"role\":\"user\",\"content\":\"${PROMPT}\"}]}"
echo
