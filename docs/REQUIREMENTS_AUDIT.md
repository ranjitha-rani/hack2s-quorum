# Quorum requirements audit

## Track fit
Chosen track: **3. Research Assistant**.

Problem: LLMs confidently invent papers, quotes, and citations.

Quorum's answer: every research response is grounded by live DuckDuckGo search, direct page fetches, three independent source agents, consensus scoring, and citation validation.

## Mandatory requirement mapping

| Requirement | How Quorum satisfies it | Where to show it |
| --- | --- | --- |
| RocketRide Cloud deployment | `pipelines/quorum.pipe` defines a RocketRide agent workflow: Chat source, RocketRide agent, HTTP Request tool, memory, Ollama LLM, and Response node. The agent calls the Quorum backend webhook. | `pipelines/quorum.pipe`, `pipelines/ROCKETRIDE_SETUP.md` |
| Live web grounding | Each run calls DuckDuckGo through three role-biased agents. The agents do not use hardcoded facts. | `backend/agents/search_agents.py`, `backend/agents/search_client.py` |
| Page verification | Top results are fetched directly so the system is not relying only on search snippets. | `backend/agents/search_client.py` |
| Relevant research search | Research questions switch the three agents into papers/benchmarks, surveys/analysis, and labs/code/community lanes. Generic homepages and low-overlap sources are filtered before consensus. | `backend/agents/search_agents.py` |
| Cited, grounded output | The writer only cites retrieved source IDs, validates citation markers, and returns source URLs to the UI. | `backend/agents/writer.py`, `frontend/app/page.tsx` |
| No source-less claims | Source-less agent findings become errors. Consensus ignores source-less findings. If no sources survive, Quorum refuses to answer. | `backend/agents/search_agents.py`, `backend/agents/consensus.py`, `backend/agents/writer.py` |
| Deep integration | DuckDuckGo is not a search bar bolted onto the UI. It is inside the core agent loop: Alpha searches official sources, Bravo searches news, Charlie searches research/community sources, then consensus and citation writing run on those retrieved URLs. | `backend/agents/pipeline.py`, `backend/agents/search_agents.py` |
| User-facing prototype | Next.js UI shows query input, Fast/Deep mode, agent progress, source counts, consensus, final answer, and source receipts. | `frontend/app/page.tsx` |

## Current pipeline story

```text
Chat
  -> RocketRide Quorum Agent
    -> HTTP Request tool
      -> FastAPI /webhook/quorum
        -> Agent Alpha: official / primary DuckDuckGo lane
        -> Agent Bravo: current news DuckDuckGo lane
        -> Agent Charlie: research / expert / community DuckDuckGo lane
        -> adaptive research mode for paper-style questions
        -> relevance filter
        -> direct page fetch
        -> consensus score
        -> citation-validated answer
  -> Return Answers
```

## Demo-safe mode

Use **Fast** mode for judging. It still does live DuckDuckGo search, page fetch, source rejection, consensus, and citations, but avoids slow local model final-writing latency.

Use **Deep** mode only when you want to show optional extra LLM extraction/verification.

## Pitch line

Quorum does not ask one model to sound confident. It asks three live-web agents to prove each other right.
