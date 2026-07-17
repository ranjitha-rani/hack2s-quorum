# Setup Checklist

## [ ] 1. RocketRide Cloud
- [ ] Sign up at https://cloud.rocketride.ai
- [ ] Install RocketRide extension
- [ ] Open `pipelines/quorum.pipe`, test locally, deploy to Cloud

## [ ] 2. DuckDuckGo search
- [ ] No API key needed
- [ ] Confirm agents return live URLs via DuckDuckGo (`backend/agents/search_client.py`)

## [ ] 3. LLM
- [ ] `OPENAI_API_KEY` in `backend/.env`
- [ ] Keep `OPENAI_RETRIES`, `OPENAI_MAX_TOKENS`, and `QUORUM_CACHE_TTL_SECONDS` set for demo safety

## [ ] 4. Cited output
- [ ] Demo: `What are the latest H1B changes?`
- [ ] Every claim has a source URL
- [ ] Use Fast mode unless judges ask for Deep mode

## [ ] 5. Local run
```bash
cd backend && source .venv/bin/activate && uvicorn main:app --reload --port 8000
cd frontend && npm run dev
```
