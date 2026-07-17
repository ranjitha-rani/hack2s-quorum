# RocketRide Cloud — Quorum + DuckDuckGo

DuckDuckGo has no separate API key. For Cloud deploy, run search inside FastAPI and call it from the RocketRide pipeline.

## Recommended Cloud topology

```
[Webhook] → [HTTP Request → your FastAPI /webhook/quorum] → [Response]
```

Your FastAPI agents already:
1. Search DuckDuckGo (Alpha / Bravo / Charlie)
2. Build consensus
3. Write a cited answer

## Steps

1. Run FastAPI somewhere reachable (laptop tunnel, Render, Railway, Fly, etc.)
2. Open `pipelines/quorum.pipe` in the RocketRide extension
3. Point the HTTP node at: `POST https://<your-host>/webhook/quorum`
   Body: `{ "question": "{{input}}" }`
4. Test on local RocketRide engine
5. Deploy to **RocketRide Cloud**
6. Confirm on https://cloud.rocketride.ai

## Local FastAPI

```bash
cd backend
source .venv/bin/activate
uvicorn main:app --reload --port 8000
```

Webhook payload:

```bash
curl -s http://localhost:8000/webhook/quorum \
  -H 'Content-Type: application/json' \
  -d '{"question":"What are the latest H1B changes?"}'
```

## Secrets
- `OPENAI_API_KEY` on the FastAPI host (and/or RocketRide LLM nodes if you expand the canvas)
- No DuckDuckGo API key
