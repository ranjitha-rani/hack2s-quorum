# Quorum

**Consensus-based AI research assistant** for HackwithSeattle 2.0.

Quorum is like asking three skeptical researchers at once: one checks primary sources, one checks live news, and one checks research/community context. The answer only appears with source URLs and a visible consensus score. The production pipeline runs on **RocketRide Cloud**.

> Track: **Research Assistant** — sourced search for every claim, multi-agent drafting and verification.

```
User question
    → Agent Alpha (official sources)  ─┐
    → Agent Bravo (news)              ─┼→ Consensus → Writer → Cited answer
    → Agent Charlie (academic/community)─┘
```

---

## Setup checklist

### 1. Local LLM
The default setup uses Ollama through the OpenAI-compatible API:

```bash
brew services start ollama
ollama pull llama3.1:8b
```

`backend/.env` should point to `http://localhost:11434/v1`.

### 2. RocketRide Cloud
1. Sign up: https://cloud.rocketride.ai
2. Install **RocketRide** VS Code / Cursor extension
3. Open `pipelines/quorum.pipe`
4. Deploy to **RocketRide Cloud** (see `pipelines/ROCKETRIDE_SETUP.md`)

### 3. DuckDuckGo search
No API key required. Agents use DuckDuckGo HTML search, the `ddgs` fallback client, and direct HTTP page fetches for live web grounding.

### 4. Demo-safe run modes
- **Fast**: default and recommended for judging. Uses DuckDuckGo + page verification + heuristic consensus + deterministic cited answer. This avoids slow local-model waits.
- **Deep**: adds LLM extraction and consensus when extra scrutiny is essential. Slower and local-model dependent.

---

## Quick start

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # defaults to local Ollama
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
| **DuckDuckGo** | Live web search per agent using role-biased queries. Every surfaced claim maps to a URL. |
| **RocketRide Cloud** | Hosts `pipelines/quorum.pipe` as the production webhook pipeline with observable stages. |
| **Next.js UI** | Agent progress, consensus score, cited answer. |
| **FastAPI** | Agent orchestration (Alpha / Bravo / Charlie → consensus → writer). |

Reliability controls: `fast` mode is default, source-less agents become errors instead of fake findings, consensus ignores source-less outputs, repeated questions are cached for 15 minutes, and slow search lanes have timeouts.

| Agent | Role | Domain bias |
|-------|------|-------------|
| **Alpha** | Official / primary | uscis.gov, dhs.gov, federalregister.gov, sec.gov, fda.gov, cdc.gov, who.int, europa.eu |
| **Bravo** | Current news | reuters.com, apnews.com, bloomberg.com, nytimes.com, wsj.com, cnbc.com, techcrunch.com |
| **Charlie** | Research / expert / community | arxiv.org, .edu, github.com, stackoverflow.com, nih.gov, PubMed, nature.com, science.org |

Before a demo, verify live search:

```bash
cd backend
source .venv/bin/activate
python -m scripts.check_search "What are the latest H1B changes?"
```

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
