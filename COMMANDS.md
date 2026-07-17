# All commands — Quorum (HackwithSeattle 2.0)

## 0) Accounts (do before coding)
```bash
# Browser
open https://app.linkup.so          # get LINKUP_API_KEY
open https://cloud.rocketride.ai    # RocketRide Cloud account
# Install RocketRide extension in Cursor/VS Code marketplace: RocketRide.rocketride
```

## 1) Clone / enter repo
```bash
cd /Users/ranjitharani/Desktop/hack2s
chmod +x setup.sh
./setup.sh
```

## 2) Keys
```bash
# backend/.env
LINKUP_API_KEY=...
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-4.1-mini
```

## 3) Run backend
```bash
cd backend
source .venv/bin/activate
uvicorn main:app --reload --port 8000
```

## 4) Run frontend
```bash
cd frontend
npm run dev
# http://localhost:3000
```

## 5) Smoke test (CLI)
```bash
cd backend
source .venv/bin/activate
python scripts/smoke_test.py "What are the latest H1B changes?"
```

## 6) API checks
```bash
curl http://localhost:8000/health
curl -s http://localhost:8000/api/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"What are the latest H1B changes?"}' | python3 -m json.tool
```

## 7) RocketRide Cloud (mandatory)
```text
1. Open pipelines/quorum.pipe in RocketRide extension
2. Connection Manager → Local → run once
3. Set LINKUP_API_KEY secret
4. Deployment → RocketRide Cloud → Deploy
5. Verify on https://cloud.rocketride.ai
```
See `pipelines/ROCKETRIDE_SETUP.md`

## 8) GitHub (for submission)
```bash
cd /Users/ranjitharani/Desktop/hack2s
git init
git add .
git commit -m "Quorum: Linkup-grounded consensus research on RocketRide Cloud"
# create repo on GitHub, then:
git remote add origin git@github.com:<YOU>/quorum.git
git push -u origin main
```
