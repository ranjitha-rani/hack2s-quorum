# Quorum

**Consensus-based AI research assistant** for HackwithSeattle 2.0.

Multiple independent agents search the live web via **DuckDuckGo**, then a consensus engine scores agreement and a writer produces a **cited** answer. The production pipeline runs on **RocketRide Cloud**.

> Track: **Research Assistant** (+ Live Fact-Checking)

```
User question
    → Agent Alpha (official sources)  ─┐
    → Agent Bravo (news)              ─┼→ Consensus → Writer → Cited answer
    → Agent Charlie (academic/community)─┘
```

---

## Setup checklist

### 1. OpenAI (or compatible LLM)
Put `OPENAI_API_KEY` in `backend/.env`.

### 2. RocketRide Cloud
1. Sign up: https://cloud.rocketride.ai
2. Install **RocketRide** VS Code / Cursor extension
3. Open `pipelines/quorum.pipe`
4. Deploy to **RocketRide Cloud** (see `pipelines/ROCKETRIDE_SETUP.md`)

### 3. DuckDuckGo search
No API key required. Agents use DuckDuckGo HTML search via `httpx` for live web results.

---

## Quick start

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add OPENAI_API_KEY
uvicorn main:app --reload --port 8000
```

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open: http://localhost:3000  
Demo: **What are the latest H1B changes?**

---

## Architecture

| Layer | Role |
|-------|------|
| **DuckDuckGo** | Live web search per agent (domain-biased queries). Every claim maps to a URL. |
| **RocketRide Cloud** | Hosts `pipelines/quorum.pipe` — observable multi-agent pipeline. |
| **Next.js UI** | Agent progress, consensus score, cited answer. |
| **FastAPI** | Agent orchestration (Alpha / Bravo / Charlie → consensus → writer). |

| Agent | Role | Domain bias |
|-------|------|-------------|
| **Alpha** | Official | uscis.gov, dhs.gov, whitehouse.gov, … |
| **Bravo** | News | reuters.com, apnews.com, bloomberg.com, … |
| **Charlie** | Academic | arxiv.org, edu, github.com, … |

---

## RocketRide Cloud

Prefer deploying a webhook pipeline that calls your FastAPI `/webhook/quorum` (DuckDuckGo runs in Python). Details in `pipelines/ROCKETRIDE_SETUP.md`.

---

## Project layout

```
backend/           # FastAPI + agents (DuckDuckGo grounded)
frontend/          # Next.js consensus UI
pipelines/         # RocketRide .pipe for Cloud
docs/              # Pitch / submission notes
```
