# All commands — Quorum

## 1) Keys
```bash
# backend/.env
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-4.1-mini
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
python scripts/smoke_test.py "What are the latest H1B changes?"
```

## 6) RocketRide Cloud
See `pipelines/ROCKETRIDE_SETUP.md` — deploy `quorum.pipe`, point webhook at FastAPI `/webhook/quorum`.
