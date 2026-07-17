# Quorum

**Consensus-based AI research assistant** for HackwithSeattle 2.0.

Multiple independent agents search the live web via **Linkup**, then a consensus engine scores agreement and a writer produces a **cited** answer. The production pipeline runs on **RocketRide Cloud**.

> Track: **Research Assistant** (+ Live Fact-Checking)

```
User question
    → Planner (optional)
    → Agent Alpha (official sources)  ─┐
    → Agent Bravo (news)              ─┼→ Consensus → Writer → Cited answer
    → Agent Charlie (academic/community)─┘
```

---

## Official checklist (do these first)

### 1. Linkup
1. Create account: https://app.linkup.so
2. Copy API key
3. Put it in `backend/.env` as `LINKUP_API_KEY=...`

### 2. RocketRide Cloud
1. Sign up: https://cloud.rocketride.ai
2. Install **RocketRide** VS Code / Cursor extension (Marketplace: `RocketRide.rocketride`)
3. Open this repo → open `pipelines/quorum.pipe` (canvas loads)
4. Connect **Development** to local engine, test once
5. Set **Deployment** connection to **RocketRide Cloud** → Deploy
6. Copy the Cloud webhook / task URL into `frontend/.env.local` as `NEXT_PUBLIC_PIPELINE_URL=...`

### 3. LLM key
RocketRide Cloud may provide managed model keys. For local FastAPI demo you need either:
- `OPENAI_API_KEY`, or
- another OpenAI-compatible endpoint

### 4. RSVP
Complete the HackwithSeattle RSVP form (credits / spot confirmation).

---

## Quick start (local demo in ~5 minutes)

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env → LINKUP_API_KEY + OPENAI_API_KEY
uvicorn main:app --reload --port 8000
```

Health check: http://localhost:8000/health

### Frontend

```bash
cd frontend
npm install
cp .env.example .env.local
# NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

Open: http://localhost:3000

Demo question: **What are the latest H1B changes?**

---

## Architecture (submission wording)

| Layer | Role |
|-------|------|
| **Linkup** | Live web search per agent (`search` + domain filters). Every claim maps to a URL. |
| **RocketRide Cloud** | Hosts `pipelines/quorum.pipe` — observable multi-agent pipeline in production. |
| **Next.js UI** | Shows per-agent progress, consensus score, cited answer. |
| **FastAPI** | Local/dev mirror of the same agent logic; also useful if Cloud webhook needs a custom Python tool host. |

### Agents

| Agent | Personality | Linkup `include_domains` bias |
|-------|-------------|-------------------------------|
| **Alpha** | Official / government | uscis.gov, dhs.gov, whitehouse.gov, federalregister.gov |
| **Bravo** | News | reuters.com, apnews.com, bloomberg.com, bbc.com, nytimes.com |
| **Charlie** | Academic / community | arxiv.org, edu, github.com, stackoverflow.com |

### Consensus

Compares the three agent findings (overlap vs conflict), outputs agreement ratio + confidence, then **Writer** drafts one answer with citations only from retrieved sources (no invented URLs).

---

## RocketRide Cloud deploy (mandatory)

1. Open `pipelines/quorum.pipe` in the RocketRide extension.
2. Wire secrets in Connection Manager:
   - Linkup API key (HTTP tool / env)
   - LLM provider key (or Cloud-managed)
3. Run once on **local** development connection.
4. Switch deployment target to **RocketRide Cloud** → **Deploy**.
5. Confirm the pipeline appears on https://cloud.rocketride.ai
6. Point the UI at the Cloud webhook:

```bash
# frontend/.env.local
NEXT_PUBLIC_API_URL=http://localhost:8000   # local agents UI
# OR when calling Cloud directly:
NEXT_PUBLIC_ROCKETRIDE_WEBHOOK_URL=https://<your-cloud-webhook>
```

> Judges require **Cloud** deployment — local/Docker alone is not enough.

---

## Project layout

```
quorum/
  backend/           # FastAPI + agents (Linkup grounded)
  frontend/          # Next.js consensus UI
  pipelines/         # RocketRide .pipe for Cloud
  docs/              # Pitch / submission notes
```

---

## Example cited output (what judges want)

```
Consensus: 3/3 agree · Confidence 91%

Answer: USCIS announced … [1]

Sources:
[1] https://www.uscis.gov/...
[2] https://www.reuters.com/...
```

Every factual sentence is backed by a Linkup-returned URL.

---

## Submission form fields (copy/paste)

- **Problem:** LLM research assistants hallucinate citations; users need live, multi-source verification.
- **RocketRide:** `quorum.pipe` — webhook → 3 search agents → consensus → writer → response, deployed on RocketRide Cloud.
- **Linkup:** Each agent calls Linkup Search with distinct domain strategies; writer only cites returned URLs.
- **Repo:** (your GitHub URL)
- **Demo:** localhost UI + Cloud pipeline URL
