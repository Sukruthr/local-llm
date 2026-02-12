#!/usr/bin/env bash
set -euo pipefail

log() {
  printf '[setup-cloudflared] %s\n' "$*"
}

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    log "missing required command: $1"
    exit 1
  fi
}

as_root() {
  if [ "$(id -u)" -eq 0 ]; then
    "$@"
    return
  fi

  require_cmd sudo
  sudo "$@"
}

if command -v cloudflared >/dev/null 2>&1; then
  log "cloudflared already installed: $(cloudflared --version)"
  exit 0
fi

require_cmd curl
require_cmd gpg
require_cmd tee

if ! command -v apt-get >/dev/null 2>&1; then
  log "apt-get not found. this installer currently supports Debian/Ubuntu only."
  exit 1
fi

CODENAME="${VERSION_CODENAME:-}"
if [ -z "${CODENAME}" ] && [ -r /etc/os-release ]; then
  CODENAME="$(. /etc/os-release && printf '%s' "${VERSION_CODENAME:-}")"
fi
if [ -z "${CODENAME}" ]; then
  CODENAME="jammy"
  log "VERSION_CODENAME not detected; defaulting to ${CODENAME}"
fi

log "adding Cloudflare apt repository for codename=${CODENAME}"
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg \
  | as_root gpg --dearmor -o /usr/share/keyrings/cloudflare-main.gpg
printf 'deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared %s main\n' "${CODENAME}" \
  | as_root tee /etc/apt/sources.list.d/cloudflared.list >/dev/null

log "installing cloudflared via apt-get"
as_root env DEBIAN_FRONTEND=noninteractive apt-get update
as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y cloudflared

log "install finished: $(cloudflared --version)"
