# Local LLM Gateway

FastAPI gateway in front of Ollama with API key auth, rate limiting, and Cloudflare Tunnel exposure.

## Prerequisites

- Docker + Docker Compose
- NVIDIA Container Toolkit (for GPU passthrough)
- `cloudflared` (for Phase 5 remote access)

## Local Stack (Docker)

```bash
docker compose -f docker/docker-compose.yml up -d --build
docker compose -f docker/docker-compose.yml ps
```

Gateway is exposed on `http://localhost:8000`.

## Config

Copy `.env.example` to `.env` and set values:

- `LLM_GATEWAY_API_KEYS`
- `LLM_GATEWAY_RATE_LIMIT`
- `CLOUDFLARE_TUNNEL_TOKEN` (only needed for named tunnel profile)

## Quick Tunnel (Phase 5)

Start tunnel in terminal 1:

```bash
cloudflared tunnel --url http://localhost:8000
```

Copy the generated `https://*.trycloudflare.com` URL.

Run smoke test in terminal 2:

```bash
TUNNEL_BASE_URL="https://your-url.trycloudflare.com" \
API_KEY="sk-your-key-here" \
bash scripts/smoke_test.sh
```

Expected final line:

```text
[smoke-test] all smoke tests passed
```

## Client Examples (Phase 6)

Install client SDK dependencies in this repo:

```bash
uv add openai langchain-openai langchain-core
```

OpenAI SDK example:

```bash
BASE_URL="https://your-url.trycloudflare.com" \
API_KEY="sk-your-key-here" \
uv run python client/example_openai_sdk.py --prompt "Hello from OpenAI SDK"
```

LangChain example:

```bash
BASE_URL="https://your-url.trycloudflare.com" \
API_KEY="sk-your-key-here" \
uv run python client/example_langchain.py --prompt "Hello from LangChain"
```

curl example:

```bash
BASE_URL="https://your-url.trycloudflare.com" \
API_KEY="sk-your-key-here" \
bash client/example_curl.sh

# 1) list models
curl -sS \
  -H "Authorization: Bearer <your-real-api-key>" \
  "https://<random>.trycloudflare.com/v1/models"

# 2) chat completion (non-stream)
curl -sS \
  -H "Authorization: Bearer <your-real-api-key>" \
  -H "Content-Type: application/json" \
  -X POST "https://<random>.trycloudflare.com/v1/chat/completions" \
  -d '{
    "model":"llama3.2:3b",
    "messages":[{"role":"user","content":"Hello"}]
  }'

# 3) chat completion (stream)
curl -N -sS \
  -H "Authorization: Bearer <your-real-api-key>" \
  -H "Content-Type: application/json" \
  -H "Accept: text/event-stream" \
  -X POST "https://<random>.trycloudflare.com/v1/chat/completions" \
  -d '{
    "model":"llama3.2:3b",
    "stream": true,
    "messages":[{"role":"user","content":"Hello"}]
  }'

```

## Current Phase Status

- Phase 0: complete
- Phase 1: complete
- Phase 2: complete
- Phase 3: complete
- Phase 4: complete
- Phase 5: complete
- Phase 6: complete
