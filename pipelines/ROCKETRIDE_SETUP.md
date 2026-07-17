# RocketRide Cloud — Quorum + DuckDuckGo

DuckDuckGo has no separate API key. For Cloud deploy, run search inside FastAPI and call it from the RocketRide pipeline. This keeps the RocketRide Cloud trace simple while the backend exposes the full multi-agent workflow.

## Recommended Cloud topology

```
[Research Intake] → [Quorum Orchestrator] → [Cited Research Brief]
                            │
                            ├─ controls Session Context
                            ├─ controls Local LLM for Deep Mode
                            ├─ controls Alpha Source Lane
                            ├─ controls Bravo Source Lane
                            ├─ controls Charlie Source Lane
                            └─ controls Consensus Writer API

[Alpha Source Lane] ─┐
[Bravo Source Lane] ─┼─ controls DuckDuckGo Lane API → POST /webhook/quorum/agent
[Charlie Source Lane]┘

[Consensus Writer API] → POST /webhook/quorum/finalize
                         receives the three AgentFinding objects
                         builds quorum consensus
                         writes the cited final brief
```

Your FastAPI research engine already:
1. Exposes one RocketRide-callable endpoint per source lane: `/webhook/quorum/agent`
2. Lets RocketRide run Alpha, Bravo, and Charlie as separate sub-agent tool calls
3. Searches DuckDuckGo inside each lane and fetches top source page text for verification
4. Protects exact user-provided URLs as primary sources
5. Exposes `/webhook/quorum/finalize` for consensus scoring and writer integration
6. Rejects source-less findings instead of fabricating citations
7. Supports research questions, URL analysis prompts, PDF-derived prompts, and 3-5 source comparison prompts from the frontend

Agent lanes:
- **Alpha:** papers, benchmarks, official/primary sources, or authoritative documentation depending on the query.
- **Bravo:** surveys, current news, broader analysis, and recent reporting.
- **Charlie:** labs, code, universities, expert/community validation, GitHub, PubMed, Nature, and other technical sources.

For the pitch: Quorum is a research assistant with a built-in citation audit. RocketRide is not just a wrapper: it is the visible production orchestrator. The parent RocketRide agent launches three child RocketRide source agents, tracks the wave, then calls a final consensus/writer tool. The backend is the retrieval and scoring engine behind those tools.

## Steps

1. Run FastAPI somewhere reachable (laptop tunnel, Render, Railway, Fly, etc.)
2. Open `pipelines/quorum.pipe` in the RocketRide extension
3. Set `QUORUM_BACKEND_URL` to your backend base URL, for example `https://<your-host>`
4. The parent RocketRide agent calls the three child lane agents in parallel
5. Each child lane calls `POST ${QUORUM_BACKEND_URL}/webhook/quorum/agent`
Default body: `{ "agent_id": "alpha|bravo|charlie", "question": "<user question>", "mode": "fast" }`

6. The parent calls `POST ${QUORUM_BACKEND_URL}/webhook/quorum/finalize`
Default body: `{ "question": "<user question>", "mode": "fast", "findings": [ ...three lane outputs... ] }`

Optional body for the original monolithic fallback endpoint: `{ "question": "{{input}}", "mode": "deep" }` to `/webhook/quorum`
7. Test on local RocketRide engine
8. Deploy to **RocketRide Cloud**
9. Confirm on https://cloud.rocketride.ai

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

## Pre-demo checks

```bash
cd backend
source .venv/bin/activate
python -m scripts.check_search "What are the latest H1B changes?"
```

You want at least 2 agents returning sources. If DuckDuckGo challenges the current network, switch to a hotspot or wait for the challenge cooldown.

## Secrets
- `OPENAI_API_KEY=ollama`, `OPENAI_BASE_URL=http://localhost:11434/v1`, and `OPENAI_MODEL=llama3.1:8b` for local demos
- `QUORUM_CACHE_TTL_SECONDS`, `QUORUM_AGENT_TIMEOUT_SECONDS`, `OPENAI_TIMEOUT_SECONDS` for demo-safe reliability controls
- No DuckDuckGo API key
