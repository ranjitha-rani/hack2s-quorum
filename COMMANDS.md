# All commands — Quorum

## 1) Local model
```bash
brew services start ollama
ollama pull llama3.1:8b
```

```bash
# backend/.env
OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_MODEL=llama3.1:8b
OPENAI_MAX_TOKENS=900
OPENAI_RETRIES=2
OPENAI_TIMEOUT_SECONDS=180
QUORUM_CACHE_TTL_SECONDS=900
QUORUM_AGENT_TIMEOUT_SECONDS=75
QUORUM_AGENT_TIMEOUT_DEEP_SECONDS=180
# DuckDuckGo needs no API key
```

## 2) Install
```bash
cd /Users/ranjitharani/Desktop/hack2s
chmod +x setup.sh
./setup.sh
```

## 3) Backend
```bash
cd backend
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

## 4) Frontend
```bash
cd frontend
npm run dev
# http://localhost:3000
```

## 5) Smoke test
```bash
cd backend && source .venv/bin/activate
python -m scripts.check_search "What are the latest H1B changes?"
python -m scripts.smoke_test --mode fast "What are the latest H1B changes?"
# optional deep mode, slower:
python -m scripts.smoke_test --mode deep "What are the latest H1B changes?"
```

## 6) RocketRide Cloud
See `pipelines/ROCKETRIDE_SETUP.md` — deploy `quorum.pipe`, point webhook at FastAPI `/webhook/quorum`.
