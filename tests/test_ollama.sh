#!/usr/bin/env bash
set -euo pipefail

MODEL="${MODEL:-llama3.2:3b}"
OLLAMA_BASE_URL="${OLLAMA_BASE_URL:-http://127.0.0.1:11434}"
MIN_TOK_PER_S="${MIN_TOK_PER_S:-10}"

log() {
  printf '[test-ollama] %s\n' "$*"
}

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    log "missing required command: $1"
    exit 1
  fi
}

verify_models_endpoint() {
  log "verifying /v1/models includes ${MODEL}"
  local response_file
  response_file="$(mktemp)"
  local rc=0

  curl -fsS "${OLLAMA_BASE_URL}/v1/models" >"${response_file}"

  if ! python3 - <<'PY' "${response_file}" "${MODEL}"
import json
import sys

path = sys.argv[1]
model = sys.argv[2]

with open(path, "r", encoding="utf-8") as f:
    data = json.load(f)

models = data.get("data", [])
ids = {item.get("id") for item in models if isinstance(item, dict)}
if model not in ids:
    print(f"[test-ollama] model {model} not found in /v1/models response")
    sys.exit(1)
PY
  then
    rc=1
  fi

  rm -f "${response_file}"
  return "${rc}"
}

verify_chat_endpoint_and_speed() {
  log "running /v1/chat/completions smoke test"
  local response_file
  response_file="$(mktemp)"
  local start_ns end_ns elapsed_s
  local rc=0
  start_ns="$(date +%s%N)"
  curl -fsS "${OLLAMA_BASE_URL}/v1/chat/completions" \
    -H 'Content-Type: application/json' \
    -d "{
      \"model\": \"${MODEL}\",
      \"messages\": [
        {\"role\": \"system\", \"content\": \"You are concise.\"},
        {\"role\": \"user\", \"content\": \"Write exactly 30 words about local inference.\"}
      ],
      \"stream\": false
    }" >"${response_file}"
  end_ns="$(date +%s%N)"

  elapsed_s="$(python3 -c "print((${end_ns} - ${start_ns}) / 1_000_000_000)")"

  if ! python3 - <<'PY' "${response_file}" "${elapsed_s}" "${MIN_TOK_PER_S}"
import json
import sys

path = sys.argv[1]
elapsed = float(sys.argv[2])
min_tps = float(sys.argv[3])

with open(path, "r", encoding="utf-8") as f:
    data = json.load(f)

if "choices" not in data or not data["choices"]:
    print("[test-ollama] invalid chat response: missing choices")
    sys.exit(1)

usage = data.get("usage", {})
completion_tokens = usage.get("completion_tokens")
if not isinstance(completion_tokens, int) or completion_tokens <= 0:
    text = data["choices"][0].get("message", {}).get("content", "")
    completion_tokens = max(1, len(text.split()))

tps = completion_tokens / elapsed if elapsed > 0 else 0
print(f"[test-ollama] completion_tokens={completion_tokens} elapsed_s={elapsed:.2f} approx_tok_per_s={tps:.2f}")
if tps < min_tps:
    print(f"[test-ollama] throughput below target: {tps:.2f} < {min_tps:.2f} tok/s")
    sys.exit(1)
PY
  then
    rc=1
  fi

  rm -f "${response_file}"
  return "${rc}"
}

print_manual_gpu_check() {
  cat <<'EOF'
[test-ollama] manual GPU check:
  1) open another terminal and run: watch -n 0.5 nvidia-smi
  2) rerun this chat command while watch is active:
     curl -sS http://127.0.0.1:11434/v1/chat/completions \
       -H 'Content-Type: application/json' \
       -d '{"model":"llama3.2:3b","messages":[{"role":"user","content":"Say hello"}],"stream":false}'
  3) verify the ollama process uses GPU memory/compute
EOF
}

require_cmd curl
require_cmd python3
verify_models_endpoint
verify_chat_endpoint_and_speed
print_manual_gpu_check
log "tests completed"
