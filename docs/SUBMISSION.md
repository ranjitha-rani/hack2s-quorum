# HackwithSeattle 2.0 — Submission notes

## Project name
**Quorum**

## One-liner
A consensus-based research assistant that reduces hallucinations by requiring multiple independent Linkup-grounded agents to agree before answering — running as a production pipeline on RocketRide Cloud.

## Problem
LLMs invent papers, quotes, and policy details. Single-search RAG still collapses into one model’s synthesis. High-stakes questions (immigration policy, regulations, research) need **live sources** and **multi-agent agreement**.

## Solution
1. Fan-out to three specialized search agents (official / news / academic)
2. Each agent calls **Linkup** for live web results (domain-biased)
3. **Consensus engine** scores overlap vs conflict (quorum)
4. **Writer** emits one answer with URL citations only from retrieved sources
5. Entire flow packaged as `pipelines/quorum.pipe` on **RocketRide Cloud**

## RocketRide Cloud pipeline structure
`Webhook → (Linkup Alpha ∥ Linkup Bravo ∥ Linkup Charlie) → Consensus prompt → Writer LLM → Response`

Local mirror for UI streaming: `backend/agents/pipeline.py`

## Linkup integration
- API: `/v1/search` via Python SDK (`linkup-sdk`) and/or HTTP nodes in `.pipe`
- Modes used: `depth=standard`, `outputType=searchResults`
- Domain filters encode agent personalities
- Writer forbidden from inventing URLs

## Example cited output
```
Consensus: 3/3 agree · Confidence 91%

USCIS guidance on H-1B indicates … [1]. Major outlets similarly report … [2].

Sources:
[1] https://www.uscis.gov/...
[2] https://www.reuters.com/...
```

## Demo script (90 seconds)
1. Open UI → paste “What are the latest H1B changes?”
2. Show Alpha/Bravo/Charlie lighting up with source counts
3. Show consensus 3/3 + confidence
4. Click a citation URL (live page)
5. Switch to RocketRide Cloud dashboard → show pipeline trace / deploy

## Repo deliverables
- Source code (this repo)
- Working prototype (UI + Cloud pipeline)
- This description
- Optional: 1-min loom + 5-slide deck
