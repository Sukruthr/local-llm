#!/usr/bin/env bash
set -euo pipefail

log() {
  printf '[install-ollama] %s\n' "$*"
}

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    log "missing required command: $1"
    exit 1
  fi
}

if command -v ollama >/dev/null 2>&1; then
  log "ollama already installed: $(ollama --version)"
  exit 0
fi

require_cmd curl
log "installing ollama"
curl -fsSL https://ollama.com/install.sh | sh
log "install finished"
