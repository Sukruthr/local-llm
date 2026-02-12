#!/usr/bin/env bash
set -euo pipefail

TUNNEL_BASE_URL="${TUNNEL_BASE_URL:-}"
API_KEY="${API_KEY:-}"
MODEL="${MODEL:-llama3.2:3b}"
MAX_RATE_TEST_REQUESTS="${MAX_RATE_TEST_REQUESTS:-120}"
REQUEST_TIMEOUT_SECONDS="${REQUEST_TIMEOUT_SECONDS:-120}"
CONNECT_TIMEOUT_SECONDS="${CONNECT_TIMEOUT_SECONDS:-20}"
SKIP_RATE_LIMIT_TEST="${SKIP_RATE_LIMIT_TEST:-0}"

log() {
  printf '[smoke-test] %s\n' "$*"
}

die() {
  log "ERROR: $*"
  exit 1
}

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    die "missing required command: $1"
  fi
}

usage() {
  cat <<'EOF'
Usage:
  TUNNEL_BASE_URL="https://your-tunnel.trycloudflare.com" \
  API_KEY="sk-your-key" \
  ./scripts/smoke_test.sh

Optional variables:
  MODEL=llama3.2:3b
  MAX_RATE_TEST_REQUESTS=120
  REQUEST_TIMEOUT_SECONDS=120
  CONNECT_TIMEOUT_SECONDS=20
  SKIP_RATE_LIMIT_TEST=0
EOF
}

if [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
  usage
  exit 0
fi

require_cmd curl
require_cmd grep
require_cmd mktemp

[ -n "${TUNNEL_BASE_URL}" ] || die "TUNNEL_BASE_URL is required"
[ -n "${API_KEY}" ] || die "API_KEY is required"

BASE_URL="${TUNNEL_BASE_URL%/}"
if [[ "${BASE_URL}" == */v1 ]]; then
  API_BASE_URL="${BASE_URL}"
else
  API_BASE_URL="${BASE_URL}/v1"
fi

tmp_body="$(mktemp)"
cleanup() {
  rm -f "${tmp_body}"
}
trap cleanup EXIT

curl_status() {
  curl -sS -o "${tmp_body}" -w "%{http_code}" \
    --connect-timeout "${CONNECT_TIMEOUT_SECONDS}" \
    --max-time "${REQUEST_TIMEOUT_SECONDS}" \
    "$@"
}

assert_status() {
  local expected="$1"
  local actual="$2"
  local context="$3"
  if [ "${actual}" != "${expected}" ]; then
    log "${context} failed. expected=${expected} actual=${actual}"
    log "response body:"
    cat "${tmp_body}"
    exit 1
  fi
}

log "testing unauthorized request (expect 401)"
status="$(curl_status "${API_BASE_URL}/models")"
assert_status "401" "${status}" "unauthorized /v1/models"

log "testing authorized models request (expect 200)"
status="$(curl_status -H "Authorization: Bearer ${API_KEY}" "${API_BASE_URL}/models")"
assert_status "200" "${status}" "authorized /v1/models"
grep -q '"data"' "${tmp_body}" || die "authorized /v1/models response missing data field"

log "testing non-stream chat completion (expect 200)"
status="$(
  curl_status \
    -H "Authorization: Bearer ${API_KEY}" \
    -H "Content-Type: application/json" \
    -X POST "${API_BASE_URL}/chat/completions" \
    -d "{\"model\":\"${MODEL}\",\"stream\":false,\"messages\":[{\"role\":\"user\",\"content\":\"Reply with ok only.\"}]}"
)"
assert_status "200" "${status}" "non-stream /v1/chat/completions"
grep -q '"choices"' "${tmp_body}" || die "non-stream completion response missing choices field"

log "testing streaming chat completion (expect 200 + [DONE])"
status="$(
  curl_status \
    -H "Authorization: Bearer ${API_KEY}" \
    -H "Content-Type: application/json" \
    -H "Accept: text/event-stream" \
    -X POST "${API_BASE_URL}/chat/completions" \
    -d "{\"model\":\"${MODEL}\",\"stream\":true,\"messages\":[{\"role\":\"user\",\"content\":\"Reply with ok only.\"}]}"
)"
assert_status "200" "${status}" "stream /v1/chat/completions"
grep -q '\[DONE\]' "${tmp_body}" || die "stream response missing [DONE] terminator"

if [ "${SKIP_RATE_LIMIT_TEST}" = "1" ]; then
  log "skipping rate-limit test (SKIP_RATE_LIMIT_TEST=1)"
else
  log "testing rate limit by calling /v1/models repeatedly"
  hit_429=0
  for i in $(seq 1 "${MAX_RATE_TEST_REQUESTS}"); do
    status="$(curl_status -H "Authorization: Bearer ${API_KEY}" "${API_BASE_URL}/models")"
    if [ "${status}" = "429" ]; then
      hit_429=1
      log "rate limit triggered on request ${i}"
      break
    fi
    if [ "${status}" != "200" ]; then
      die "unexpected status during rate-limit test: ${status}"
    fi
  done

  if [ "${hit_429}" -ne 1 ]; then
    die "did not observe 429 within ${MAX_RATE_TEST_REQUESTS} requests; lower gateway rate limit or increase MAX_RATE_TEST_REQUESTS"
  fi
fi

log "all smoke tests passed"
