# Restart Runbook

Use this after reboot to bring the local LLM gateway back online.

## 1. Start the stack

```bash
cd /home/bava/local-llm
docker compose -f docker/docker-compose.yml up -d
docker compose -f docker/docker-compose.yml ps
```

Expected:
- `local-llm-ollama` is `Up (healthy)`
- `local-llm-gateway` is `Up`

## 2. Check local health

```bash
curl http://localhost:8000/health
```

Expected:

```json
{"status":"ok"}
```

## 3. Start Cloudflare quick tunnel

Run in terminal 1 and keep it running:

```bash
cloudflared tunnel --url http://localhost:8000
```

Copy the generated URL:
- `https://<random>.trycloudflare.com`

Note:
- Quick tunnel URL changes after restart.

## 4. Verify remote access

Run in terminal 2:

```bash
cd /home/bava/local-llm
TUNNEL_BASE_URL="https://<random>.trycloudflare.com" \
API_KEY="<your-real-api-key>" \
bash scripts/smoke_test.sh
```

Expected final line:

```text
[smoke-test] all smoke tests passed
```

## 5. Test clients (optional)

```bash
BASE_URL="https://<random>.trycloudflare.com" \
API_KEY="<your-real-api-key>" \
uv run python client/example_openai_sdk.py --prompt "hello"
```

```bash
BASE_URL="https://<random>.trycloudflare.com" \
API_KEY="<your-real-api-key>" \
uv run python client/example_langchain.py --prompt "hello"
```

```bash
BASE_URL="https://<random>.trycloudflare.com" \
API_KEY="<your-real-api-key>" \
bash client/example_curl.sh
```

## Troubleshooting

- If `docker compose ps` fails:
  - Start Docker Desktop / Docker daemon first.
- If `/health` fails:
  - Check gateway logs:
    ```bash
    docker compose -f docker/docker-compose.yml logs --tail=100 gateway
    ```
- If tunnel starts but requests fail:
  - Confirm gateway is reachable locally at `http://localhost:8000/health`.
- If auth fails:
  - Verify `.env` key matches the key you send in `Authorization: Bearer ...`.

## Optional: persistent tunnel (no manual quick tunnel each boot)

Use named tunnel token with compose `tunnel` profile:

1. Set in `.env`:
   - `CLOUDFLARE_TUNNEL_TOKEN=<your-token>`
2. Start with profile:
   ```bash
   docker compose -f docker/docker-compose.yml --profile tunnel up -d
   ```

This avoids the changing quick-tunnel URL and manual tunnel terminal.
