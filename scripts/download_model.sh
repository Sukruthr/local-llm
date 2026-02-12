#!/usr/bin/env bash
set -euo pipefail

MODEL="${MODEL:-llama3.2:3b}"
OLLAMA_BASE_URL="${OLLAMA_BASE_URL:-http://127.0.0.1:11434}"

log() {
  printf '[download-model] %s\n' "$*"
}

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    log "missing required command: $1"
    exit 1
  fi
}

is_ollama_ready() {
  curl -fsS "${OLLAMA_BASE_URL}/api/tags" >/dev/null 2>&1
}

start_ollama_if_needed() {
  if is_ollama_ready; then
    log "ollama server already reachable at ${OLLAMA_BASE_URL}"
    return
  fi

  log "starting ollama server in background"
  nohup ollama serve >/tmp/ollama-serve.log 2>&1 &

  for _ in $(seq 1 30); do
    if is_ollama_ready; then
      log "ollama server is ready"
      return
    fi
    sleep 1
  done

  log "ollama server did not become ready in time"
  log "check /tmp/ollama-serve.log"
  exit 1
}

require_cmd curl
require_cmd ollama
start_ollama_if_needed
if ollama list | awk 'NR>1 {print $1}' | grep -Fxq "${MODEL}"; then
  log "model already present locally: ${MODEL}"
  exit 0
fi

log "model not found locally, pulling: ${MODEL}"
ollama pull "${MODEL}"
log "model pull finished"
