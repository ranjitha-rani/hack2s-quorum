# Quorum

**Quorum** is a consensus research assistant for HackwithSeattle 2.0.

It is built for the **Research Assistant** track: LLMs confidently cite papers, sources, and quotes that may not exist or may not support the answer. Quorum makes the model prove its answer with live evidence, multiple source lanes, consensus scoring, and clickable source receipts.

> Ask the web. Make it prove itself.

---

## What Quorum Does

Quorum supports four research workflows:

- **Research question:** ask a live web-grounded question.
- **URL analysis:** paste a paper, article, arXiv link, GitHub repo, or policy URL.
- **PDF upload:** upload one PDF and get a summary based on the PDF content.
- **Source collection:** compare 3-5 links or papers.

The app returns:

- Plain-language summary
- Key findings
- Consensus and confidence
- Agent coverage
- Readable source receipts
- Follow-up questions
- Prior research context for follow-up turns

---

## Why It Matters

Most AI research assistants fail in three ways:

1. They cite things that do not exist.
2. They cite real links that do not support the claim.
3. They hide uncertainty behind fluent writing.

Quorum treats research as an evidence pipeline:

1. Retrieve live sources.
2. Fetch and inspect page text.
3. Compare independent source lanes.
4. Reject source-less answers.
5. Return a cited answer only when the evidence trail exists.

---

## RocketRide Pipeline

RocketRide is not just a wrapper around the backend. It is the visible production orchestrator.

The current `pipelines/quorum.pipe` is organized as:

```text
1 Research Intake
        |
2 Quorum Orchestrator
        |
        |-- 3A Alpha Sources  ----\
        |-- 3B Bravo Sources  ----- > 4 DuckDuckGo Fetch
        |-- 3C Charlie Sources ----/
        |
5 Consensus Writer
        |
6 Cited Research Brief
```

Shared RocketRide controls:

- **Deep Mode LLM:** local Ollama model for deeper extraction when needed.
- **Memory:** run/session context for follow-up workflow.

RocketRide responsibilities:

- Receives the research task.
- Runs Alpha, Bravo, and Charlie as RocketRide sub-agent tools.
- Tracks the multi-agent wave.
- Sends the lane findings into the consensus writer.
- Returns the final cited research brief.

Backend responsibilities:

- DuckDuckGo live search.
- Direct page fetching and verification.
- Exact URL protection for pasted links.
- PDF extraction and PDF-only analysis.
- Consensus scoring.
- Citation-safe answer writing.

---

## Agent Lanes

| Agent | Role | What it looks for |
|---|---|---|
| **Alpha** | Papers & primary sources | arXiv, ACL, OpenReview, ACM, IEEE, official docs, primary sources |
| **Bravo** | Surveys & analysis | surveys, current reporting, technical explainers, broader synthesis |
| **Charlie** | Labs, code & validation | GitHub, labs, implementation notes, community and expert validation |

For policy or current-event questions, the lanes adapt toward official sources, news, and expert/community sources.

---

## Grounding and Correctness

Quorum has several guardrails built for hackathon judging:

- Exact pasted URLs are fetched directly and treated as primary evidence.
- arXiv pages are parsed for title and abstract instead of noisy page navigation.
- DuckDuckGo is used for live search, with direct page text fetches after search.
- Source-less findings become errors instead of fake citations.
- The final writer only cites retrieved source IDs.
- PDF upload uses a dedicated PDF analysis path, not a fake web-search path.
- Fast mode is deterministic and demo-safe; deep mode adds local LLM extraction.
- Fast lanes use `QUORUM_AGENT_TIMEOUT_SECONDS`; deep lanes use `QUORUM_AGENT_TIMEOUT_DEEP_SECONDS` because local LLM extraction is slower.

---

## Tech Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js |
| Backend | FastAPI |
| Search | DuckDuckGo HTML + `ddgs` fallback |
| Local model | Ollama through OpenAI-compatible API |
| Pipeline orchestration | RocketRide Cloud / RocketRide `.pipe` |
| PDF extraction | `pypdf` |

---

## Quick Start

### 1. Start Ollama

```bash
brew services start ollama
ollama pull llama3.1:8b
```

### 2. Start Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload --port 8000
```

For fresh demo runs with no cache:

```bash
QUORUM_CACHE_TTL_SECONDS=0 uvicorn main:app --reload --port 8000
```

### 3. Start Frontend

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open:

```text
http://localhost:3000
```

---

## Demo Queries

Research question:

```text
What does current research say about citation faithfulness in large language models?
```

URL analysis:

```text
https://arxiv.org/abs/2602.23571
```

Research benchmark:

```text
What are the latest benchmarks for evaluating LLM research assistants?
```

Current policy:

```text
Has the EU AI Act started applying yet, and what parts are active now?
```

---

## RocketRide Cloud Setup

1. Sign up at `https://cloud.rocketride.ai`.
2. Install the RocketRide VS Code / Cursor extension.
3. Open `pipelines/quorum.pipe`.
4. Set `QUORUM_BACKEND_URL` to your deployed FastAPI backend URL.
5. Deploy the pipeline to RocketRide Cloud.

RocketRide-facing backend endpoints:

| Endpoint | Purpose |
|---|---|
| `POST /webhook/quorum/agent` | Runs one Alpha/Bravo/Charlie source lane |
| `POST /webhook/quorum/finalize` | Builds consensus and final cited answer |
| `POST /webhook/quorum` | Monolithic fallback endpoint |

Detailed setup: `pipelines/ROCKETRIDE_SETUP.md`

---

## Smoke Tests

Check DuckDuckGo retrieval:

```bash
cd backend
source .venv/bin/activate
python -m scripts.check_search "What does current research say about citation faithfulness in large language models?"
```

Run the full fast path:

```bash
python -m scripts.smoke_test --mode fast "What does current research say about citation faithfulness in large language models?"
```

Optional deep mode:

```bash
python -m scripts.smoke_test --mode deep "What does current research say about citation faithfulness in large language models?"
```

---

## Project Layout

```text
backend/       FastAPI backend, agents, search, consensus, PDF analyzer
frontend/      Next.js interactive research UI
pipelines/     RocketRide pipeline and cloud setup notes
docs/          Submission and pitch notes
```

---

## Pitch Line

Quorum does not ask one model to sound confident. It asks three live-web source lanes to prove each other right.
