# HackwithSeattle 2.0 — Submission notes

## Project name
**Quorum**

## Track
**3. Research Assistant** — LLMs confidently cite papers and quotes that do not exist. Quorum forces every factual answer through live sourced search, page verification, and multi-agent agreement.

## One-liner
A consensus research assistant that asks three skeptical web agents to verify the same question before answering — with live DuckDuckGo sources, visible agreement, and a RocketRide Cloud pipeline.

## Problem
LLMs invent papers, quotes, and policy details. High-stakes questions need **live sources** and **multi-agent agreement**.

## Solution
1. Fan-out to three specialized source lanes: official, news, and research/community
2. Each agent calls **DuckDuckGo** for live web results using source-biased queries
3. Top source pages are fetched directly to verify text beyond snippets
4. Source-less findings are rejected instead of summarized
5. **Consensus engine** scores overlap vs conflict
6. **Writer** emits one answer with URL citations only from retrieved sources
7. Packaged as `pipelines/quorum.pipe` on **RocketRide Cloud**

## RocketRide Cloud pipeline structure
`Chat → Quorum RocketRide Agent → Response`

The RocketRide agent controls an HTTP Request tool, an Ollama LLM, and run-scoped memory. The HTTP tool calls the deployed FastAPI endpoint `POST /webhook/quorum`, where the Alpha/Bravo/Charlie DuckDuckGo lanes run.

The `.pipe` makes RocketRide the production orchestrator: Chat input flows into the Quorum agent, the agent uses the HTTP Request tool to invoke the grounding pipeline, and the response node returns the cited answer. The backend response includes observable stage data: Alpha/Bravo/Charlie source counts, consensus score, conflicts, answer, and source URLs.

Local mirror: `backend/agents/pipeline.py`

## DuckDuckGo integration
- Live web search via DuckDuckGo HTML plus `ddgs` fallback (`backend/agents/search_client.py`)
- Domain bias via `site:` operators + post-filter
- Top result page text is fetched for verification
- Writer forbidden from inventing URLs
- Citation markers are validated against retrieved source ids

## Cost and reliability controls
- Fast mode is default for demos: 3 DuckDuckGo agents, page verification, heuristic consensus, deterministic cited response
- Deep mode enables LLM extraction and LLM consensus only when extra scrutiny is worth the latency
- Local Ollama model is configured through the OpenAI-compatible API
- Repeated questions are cached for 15 minutes by default
- Search lanes have timeouts so one blocked lane cannot freeze the demo

## Demo script
1. UI → “What are the latest H1B changes?”
2. Keep mode on **Fast** for the live demo
3. Show Alpha/Bravo/Charlie source counts
4. Show consensus + confidence
5. Click a citation
6. Show RocketRide Cloud deploy/trace

## Pitch line
“Quorum does not ask one model to sound confident. It asks three live-web agents to prove each other right.”
