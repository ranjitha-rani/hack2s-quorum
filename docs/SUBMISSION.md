# HackwithSeattle 2.0 — Submission notes

## Project name
**Quorum**

## One-liner
A consensus-based research assistant that reduces hallucinations by requiring multiple independent DuckDuckGo-grounded agents to agree before answering — running as a production pipeline on RocketRide Cloud.

## Problem
LLMs invent papers, quotes, and policy details. High-stakes questions need **live sources** and **multi-agent agreement**.

## Solution
1. Fan-out to three specialized search agents (official / news / academic)
2. Each agent calls **DuckDuckGo** for live web results (domain-biased)
3. **Consensus engine** scores overlap vs conflict
4. **Writer** emits one answer with URL citations only from retrieved sources
5. Packaged as `pipelines/quorum.pipe` on **RocketRide Cloud**

## RocketRide Cloud pipeline structure
`Webhook → HTTP(FastAPI /webhook/quorum) → Response`  
(or native fan-out nodes calling the same agent logic)

Local mirror: `backend/agents/pipeline.py`

## DuckDuckGo integration
- Live web search via DuckDuckGo HTML (`backend/agents/search_client.py`, httpx)
- Domain bias via `site:` operators + post-filter
- Writer forbidden from inventing URLs

## Demo script
1. UI → “What are the latest H1B changes?”
2. Show Alpha/Bravo/Charlie source counts
3. Show consensus + confidence
4. Click a citation
5. Show RocketRide Cloud deploy/trace
