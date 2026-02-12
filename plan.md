# Self-Hosted LLM API Service - Implementation Plan

## Context

**Problem:** You want to run an LLM (Llama) on your local machine and access it securely over the internet from another laptop — like a personal OpenAI API. The setup must be portable so it can be redeployed on Colab, a VPS, or another machine with minimal changes.

**Current system:** WSL2 Ubuntu 22.04, GTX 1060 6GB, 7.7GB RAM, 947GB disk, Python 3.10, `uv` installed. No Docker, Ollama, or LLM tools installed yet.

**Approach:** Layered architecture — Ollama (LLM engine) + FastAPI (API gateway with auth) + Cloudflare Tunnel (secure internet exposure). All config via environment variables, containerized with Docker for portability. Built and tested incrementally, phase by phase.

---

## Architecture Overview

```
[Client Laptop]                    [Your Machine (WSL2)]
     |                                    |
     | HTTPS (api key in header)          |
     v                                    v
[Cloudflare Tunnel] ---HTTP---> [FastAPI Gateway :8000]
                                  - API key auth
                                  - Rate limiting
                                  - Request logging
                                         |
                                    HTTP (localhost)
                                         v
                                  [Ollama :11434]
                                  - llama3.2:3b
                                  - GPU accelerated
```

**Why FastAPI on top of Ollama?** Ollama has zero built-in authentication. Without the gateway, anyone with the tunnel URL could use your GPU. The gateway adds auth, rate limiting, logging, and abstracts the backend so you can swap Ollama for vLLM/llama.cpp later.

---

## Key Decisions

| Decision | Choice | Why |
|----------|--------|-----|
| LLM backend | Ollama | User choice. Easy model management, native OpenAI-compatible API |
| Model | `llama3.2:3b` (Q4_K_M, ~2GB) | Fits 6GB VRAM with headroom for KV cache. ~50 tok/s. 7B+ models leave no room for context |
| API gateway | Custom FastAPI | Full control over auth/logging. LiteLLM is overkill for single-backend |
| Internet exposure | Cloudflare Tunnel | Free HTTPS, no port forwarding, works behind NAT |
| Config | Environment variables (pydantic-settings) | Portable across any environment |
| Packaging | Docker Compose | Portable, reproducible, GPU passthrough via nvidia-container-toolkit |
| Install order | Native first, Docker later | Debug GPU without Docker abstraction layer, then containerize |

---

## Project Structure

```
/home/bava/local-llm/
├── pyproject.toml              # Dependencies (fastapi, httpx, pydantic-settings, slowapi, uvicorn)
├── .env.example                # Config template
├── .env                        # Actual config (gitignored)
├── .gitignore
├── src/llm_gateway/
│   ├── main.py                 # FastAPI app, lifespan, router wiring
│   ├── config.py               # Pydantic Settings (env-based config)
│   ├── middleware/
│   │   ├── auth.py             # API key validation (Bearer + X-API-Key)
│   │   ├── rate_limit.py       # slowapi rate limiter (keyed by API key)
│   │   └── logging.py          # Request/response logging
│   ├── routes/
│   │   ├── health.py           # /health, /ready
│   │   └── proxy.py            # /v1/* proxy to Ollama (streaming + non-streaming)
│   └── backends/
│       ├── base.py             # Abstract backend interface
│       └── ollama.py           # Ollama httpx implementation
├── tests/
│   ├── conftest.py             # Fixtures (test client, mock backend)
│   ├── test_health.py
│   ├── test_auth.py
│   ├── test_proxy.py
│   └── test_rate_limit.py
├── scripts/
│   ├── setup_ollama.sh         # Install Ollama + pull model
│   ├── setup_cloudflared.sh    # Install cloudflared
│   └── smoke_test.sh           # End-to-end test script
├── docker/
│   ├── Dockerfile              # Multi-stage build for gateway
│   └── docker-compose.yml      # Full stack: ollama + gateway + cloudflared
└── client/
    ├── example_openai_sdk.py   # OpenAI Python SDK example
    ├── example_curl.sh         # curl examples
    └── example_langchain.py    # LangChain example
```

---

## Phase-by-Phase Build Plan

### Phase 0: Project Scaffolding
**Build (completed):**
- Init git repo, uv project, directory structure
- `pyproject.toml` with deps: `fastapi[standard]`, `httpx`, `pydantic-settings`, `slowapi`, `uvicorn[standard]`
- Dev deps: `pytest`, `pytest-asyncio`, `ruff`
- `.env.example`, `.gitignore`

**Status (completed in repo):**
- Created project scaffold directories (`src/llm_gateway/*`, `tests`, `scripts`, `docker`, `client`)
- Added dependencies via `requirements` + `uv add -r requirements`
- Added `.env.example` and updated `.gitignore`

**Test gate:**
- `uv sync` succeeds
- `uv run python -c "import fastapi"` works
- `uv run pytest --collect-only` runs without errors

**Test gate result:**
- `uv sync`: pass
- `uv run python -c "import fastapi"`: pass
- `uv run pytest --collect-only`: executed, no tests collected (exit code 5); accepted for now and continue to Phase 1

---

### Phase 1: Ollama + GPU Verification
**Build (completed):**
- Installed Ollama (`ollama version 0.15.6`)
- Added Phase 1 scripts:
  - `scripts/install_ollama.sh`
  - `scripts/download_model.sh` (skip pull if model already exists)
  - `tests/test_ollama.sh`
- Pulled model `llama3.2:3b`

**Test gate result: pass**
- `curl http://127.0.0.1:11434/v1/models` lists `llama3.2:3b`
- `curl http://127.0.0.1:11434/v1/chat/completions` returns valid responses
- `ollama ps` reports `PROCESSOR: 100% GPU` during inference
- `./scripts/test_ollama.sh` passed with `approx_tok_per_s=16.73` (>10 tok/s)

---

### Phase 2: FastAPI Gateway - Core Proxy (No Auth)
**Build (completed):**
- `src/llm_gateway/config.py` — Pydantic Settings with `LLM_GATEWAY_` prefix
- `src/llm_gateway/backends/base.py` — abstract interface (`proxy_request`, `health_check`, `proxy_stream_request`)
- `src/llm_gateway/backends/ollama.py` — httpx-based proxy with streaming support
- `src/llm_gateway/routes/health.py` — `/health`, `/ready`
- `src/llm_gateway/routes/proxy.py` — `/v1/models`, `/v1/chat/completions` passthrough (streaming + non-streaming)
- `src/llm_gateway/main.py` — FastAPI app with lifespan (shared httpx client + backend wiring)
- Tests: `tests/conftest.py` (adds `src/` to import path for `uv run pytest`), `tests/test_health.py`, `tests/test_proxy.py`

**Key detail:** Ollama already speaks OpenAI format at `/v1/*`. The proxy doesn't translate — it forwards directly. This keeps the code simple.

**Test gate:**
- `curl localhost:8000/health` returns `{"status": "ok"}`
- `curl localhost:8000/v1/models` returns same data as Ollama
- Chat completion through gateway works (streaming and non-streaming)
- `uv run pytest` passes

**Test gate result: pass**
- `curl http://127.0.0.1:8000/health` → HTTP 200, `{"status":"ok"}`
- `curl http://127.0.0.1:8000/v1/models` → HTTP 200 and model list including `llama3.2:3b`
- `curl http://127.0.0.1:8000/v1/chat/completions` (non-stream) → HTTP 200 with valid OpenAI-format response
- `curl http://127.0.0.1:8000/v1/chat/completions` (`"stream": true`) → HTTP 200 with SSE chunks and `[DONE]`
- `uv run pytest` → `6 passed` (`tests/test_health.py`, `tests/test_proxy.py`)

**Observation (implementation detail):**
- Route tests use async `httpx.ASGITransport` instead of `TestClient` in this environment for stable in-memory app testing.

---

### Phase 3: Auth, Rate Limiting, Logging
**Build (completed):**
- `src/llm_gateway/middleware/auth.py` — validates `Authorization: Bearer sk-xxx` or `X-API-Key: sk-xxx` against `LLM_GATEWAY_API_KEYS`; protects `/v1/*`; returns OpenAI-style 401 payloads.
- `src/llm_gateway/middleware/rate_limit.py` — `slowapi` limiter keyed by API key (not IP), configurable with `LLM_GATEWAY_RATE_LIMIT`.
- `src/llm_gateway/middleware/logging.py` — structured access logs with timestamp, method, path, masked API key, status, latency, model.
- `src/llm_gateway/main.py` — middleware wiring for auth, logging, and limiter configuration.
- `src/llm_gateway/routes/proxy.py` — limiter decorators on `/v1/models` and `/v1/chat/completions`.
- Tests added/updated: `tests/test_auth.py`, `tests/test_rate_limit.py`, `tests/test_logging.py`, and updated `tests/test_proxy.py` for authenticated `/v1/*` requests.

**Test gate:**
- No API key → 401
- Wrong API key → 401
- Valid API key → 200
- `/health` and `/ready` work without auth
- Exceeding rate limit → 429
- Logs show structured request info
- `uv run pytest` passes

**Test gate result: pass**
- Auth coverage: missing/wrong key rejected with 401; valid `Bearer` and `X-API-Key` accepted (`tests/test_auth.py`).
- Health/readiness remain open without API key (`tests/test_auth.py`, `tests/test_rate_limit.py`).
- Rate limit coverage: 429 on limit breach and isolation per API key (`tests/test_rate_limit.py`).
- Logging coverage: structured log payload validated for success, unauthorized requests, and health endpoint (`tests/test_logging.py`).
- Full suite: `uv run pytest -q` → `17 passed`.

---

### Phase 4: Docker Containerization
**Build (completed):**
- Installed Docker Engine + Compose + NVIDIA Container Toolkit on WSL2.
- Added `docker/Dockerfile` (multi-stage build with `uv`, runtime runs `uvicorn llm_gateway.main:app`).
- Added `docker/docker-compose.yml` with:
  - `ollama` service (GPU reservation via `deploy.resources.reservations.devices`)
  - `gateway` service (builds from `docker/Dockerfile`, reads `../.env`)
  - `tunnel` service stub (optional `tunnel` profile using `cloudflared`)
- Created `.env` for compose startup and set gateway auth/rate-limit variables.
- Pulled model in container: `llama3.2:3b`.

**Implementation fixes made during Phase 4:**
- Removed host port publish from `ollama` in `docker/docker-compose.yml` to avoid conflict with native Ollama already bound on `127.0.0.1:11434`.
- Fixed container startup crash caused by `LLM_GATEWAY_API_KEYS` parsing by setting `enable_decoding=False` in `src/llm_gateway/config.py` and keeping custom CSV/JSON parsing logic in validator.

**Test gate result: mostly pass (with one criterion pending decision)**
- Docker runtime prerequisites: pass
  - `docker info` shows daemon healthy and `nvidia` runtime available.
- Gateway image build: pass
  - `docker build -f docker/Dockerfile -t local-llm-gateway:phase4 .` completed successfully.
- Compose startup: pass
  - `docker compose -f docker/docker-compose.yml up -d --build` starts `ollama` (healthy) + `gateway` (running on `:8000`).
- Containerized API functional tests: pass
  - `GET /health` → 200
  - `GET /v1/models` with API key → 200
  - `GET /v1/models` without API key → 401
  - `POST /v1/chat/completions` non-stream → 200
  - `POST /v1/chat/completions` stream → SSE chunks + `[DONE]`
- Performance comparison (native vs dockerized): measured, but strict threshold not met
  - Native (3-run avg): `17.12 tok/s`
  - Docker gateway (3-run avg): `26.73 tok/s`
  - Delta vs native: `+56.2%` (better throughput, but not "within 10%" as written in original gate).

**Outstanding item from original Phase 4 gate:**
- "All Phase 3 tests pass against dockerized stack" has not been fully recorded in this phase log yet; endpoint-level Phase 3 behaviors are validated via live curl checks above.

---

### Phase 5: Cloudflare Tunnel + Remote Access
**Build (completed):**
- Install cloudflared
- Quick tunnel: `cloudflared tunnel --url http://localhost:8000`
- `scripts/smoke_test.sh` — full remote test
- Add tunnel to docker-compose (already stubbed in Phase 4)

**Test gate:**
- HTTPS URL accessible from a different network
- Auth works through tunnel (401 without key, 200 with key)
- Chat completions work remotely
- Streaming SSE works through tunnel
- Rate limiting works through tunnel

**Test gate result: pass**
- `cloudflared version` -> `2026.2.0`
- Quick tunnel created successfully with HTTPS URL:
  - `https://restricted-conferences-induction-visibility.trycloudflare.com`
- Remote smoke test passed via:
  - `TUNNEL_BASE_URL="https://restricted-conferences-induction-visibility.trycloudflare.com" API_KEY="sk-your-key-here" bash scripts/smoke_test.sh`
- Smoke test output confirmed:
  - unauthorized request rejected (401)
  - authorized request succeeds (200)
  - non-stream completion succeeds
  - streaming completion includes `[DONE]`
  - rate limit triggered on request 61 (consistent with `60/minute`)

---

### Phase 6: Client Examples
**Build (completed):**
- `client/example_openai_sdk.py` — 5-line OpenAI SDK setup pointing to tunnel URL
- `client/example_curl.sh` — curl one-liners
- `client/example_langchain.py` — LangChain ChatOpenAI pointed at our API

**Test gate:**
- OpenAI SDK completes a chat request through the tunnel
- Streaming works with OpenAI SDK
- LangChain example runs

**Test gate result: pass**
- Installed client dependencies in project env:
  - `uv add openai langchain-openai langchain-core`
- OpenAI SDK through tunnel:
  - non-stream call succeeded
  - stream call succeeded (`Phase 6: OpenAI Stream OK`)
- LangChain through tunnel:
  - non-stream call succeeded (`phase6-langchain-nonstream-ok`)
  - stream call succeeded (SSE output returned)
- curl example through tunnel:
  - non-stream response returned valid OpenAI-format JSON
  - streaming response returned SSE `data:` chunks

---

## Portability Matrix

| Target | What changes | What stays the same |
|--------|-------------|-------------------|
| Another Linux laptop | Install Ollama, `uv sync`, set `.env` | All code, all config structure |
| Google Colab | Install Ollama + cloudflared via script, `uv sync` | All code |
| Cloud VPS (with GPU) | `docker compose up` | Everything (Docker handles it all) |
| Swap to vLLM backend | Write `backends/vllm.py`, change env var | Gateway, auth, tunnel, client code |

The `.env.example` documents every config variable:
```
LLM_GATEWAY_API_KEYS=sk-your-key-here
LLM_GATEWAY_OLLAMA_BASE_URL=http://localhost:11434
LLM_GATEWAY_PORT=8000
LLM_GATEWAY_RATE_LIMIT=60/minute
LLM_GATEWAY_LOG_LEVEL=info
```

---

## Security Summary

- **Auth:** API keys validated at gateway. Ollama never exposed directly.
- **Transport:** HTTPS via Cloudflare (auto TLS). Local traffic stays on localhost.
- **Rate limiting:** Per-key, in-memory (no Redis needed for personal use).
- **Secrets:** `.env` gitignored, never baked into Docker images.
- **Errors:** OpenAI-format error responses so client SDKs handle them correctly.

---

## Verification (End-to-End)

After all phases, this should work from the remote laptop:

```python
from openai import OpenAI

client = OpenAI(
    base_url="https://your-tunnel.trycloudflare.com/v1",
    api_key="sk-your-key",
)

response = client.chat.completions.create(
    model="llama3.2:3b",
    messages=[{"role": "user", "content": "Hello!"}],
)
print(response.choices[0].message.content)
```

---

## Tech Stack

| Component | Tool |
|-----------|------|
| Package manager | uv (already installed) |
| LLM engine | Ollama |
| Model | llama3.2:3b (~2GB VRAM) |
| API framework | FastAPI |
| HTTP client | httpx (async, streaming) |
| Config | pydantic-settings |
| Rate limiting | slowapi |
| Server | uvicorn |
| Tunnel | cloudflared (Cloudflare Tunnel) |
| Containers | Docker Compose + nvidia-container-toolkit |
| Testing | pytest + pytest-asyncio |
| Linting | ruff |
