# Model Management Guide

This project uses Ollama (inside Docker) as the model backend.  
To change models, you manage them in the Ollama container and pass the model name in each request.

## 1. Pull a new model

```bash
cd /home/bava/local-llm
docker compose -f docker/docker-compose.yml exec ollama ollama pull qwen2.5:3b
```

Replace `qwen2.5:3b` with any Ollama model tag you want.

## 2. List installed models

```bash
docker compose -f docker/docker-compose.yml exec ollama ollama list
```

## 3. Use a different model in requests

No gateway code change is required.  
Send the model name in the request.

### Curl example

```bash
MODEL="qwen2.5:3b" \
BASE_URL="https://<your-tunnel>.trycloudflare.com" \
API_KEY="<your-real-api-key>" \
bash client/example_curl.sh
```

### OpenAI SDK example

```bash
BASE_URL="https://<your-tunnel>.trycloudflare.com" \
API_KEY="<your-real-api-key>" \
uv run python client/example_openai_sdk.py \
  --model qwen2.5:3b \
  --prompt "hello"
```

### LangChain example

```bash
BASE_URL="https://<your-tunnel>.trycloudflare.com" \
API_KEY="<your-real-api-key>" \
uv run python client/example_langchain.py \
  --model qwen2.5:3b \
  --prompt "hello"
```

## 4. Remove a model (optional)

```bash
docker compose -f docker/docker-compose.yml exec ollama ollama rm qwen2.5:3b
```

## Notes

- Your API key stays the same unless you rotate it in `.env`.
- The quick tunnel URL changes when the quick tunnel restarts.
- You can verify model names remotely with:

```bash
curl -sS -H "Authorization: Bearer <your-real-api-key>" \
  https://<your-tunnel>.trycloudflare.com/v1/models
```
