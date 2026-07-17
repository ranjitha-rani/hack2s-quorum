#!/usr/bin/env bash
# One-shot local setup for Quorum (HackwithSeattle 2.0)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"

echo "==> Backend venv + deps"
cd "$ROOT/backend"
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Created backend/.env — add LINKUP_API_KEY and OPENAI_API_KEY"
fi

echo "==> Frontend deps"
cd "$ROOT/frontend"
if [[ ! -f .env.local ]]; then
  cp .env.example .env.local
fi
npm install

echo ""
echo "Done."
echo "1) Edit backend/.env with API keys"
echo "2) Terminal A:  cd backend && source .venv/bin/activate && uvicorn main:app --reload --port 8000"
echo "3) Terminal B:  cd frontend && npm run dev"
echo "4) Open http://localhost:3000"
echo "5) Deploy pipelines/quorum.pipe to RocketRide Cloud (see pipelines/ROCKETRIDE_SETUP.md)"
