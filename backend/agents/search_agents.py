from __future__ import annotations

import json
from typing import Any, Callable

from .linkup_client import search_web
from .llm import chat_json
from .models import AgentFinding, Source

ProgressCb = Callable[[str, dict[str, Any]], None]


AGENT_SPECS: dict[str, dict[str, Any]] = {
    "alpha": {
        "name": "Agent Alpha",
        "role": "Official Sources",
        "prompt": (
            "You prefer government, official agency sites, company blogs, "
            "and primary regulatory documents. Prioritize USCIS, DHS, White House, "
            "Federal Register, and official .gov pages."
        ),
        "domains": [
            "uscis.gov",
            "dhs.gov",
            "whitehouse.gov",
            "federalregister.gov",
            "state.gov",
            "justice.gov",
            "congress.gov",
        ],
        "query_prefix": "official government policy",
    },
    "bravo": {
        "name": "Agent Bravo",
        "role": "News",
        "prompt": (
            "You prefer reputable news wires and outlets: Reuters, AP, BBC, "
            "Bloomberg, NYT, WSJ, The Verge. Focus on recent reporting and dated claims."
        ),
        "domains": [
            "reuters.com",
            "apnews.com",
            "bbc.com",
            "bloomberg.com",
            "nytimes.com",
            "wsj.com",
            "theverge.com",
            "cnn.com",
        ],
        "query_prefix": "latest news reporting",
    },
    "charlie": {
        "name": "Agent Charlie",
        "role": "Academic & Community",
        "prompt": (
            "You prefer research papers, university pages, expert blogs, "
            "GitHub discussions, and practitioner communities (Stack Overflow, etc.)."
        ),
        "domains": [
            "arxiv.org",
            "edu",
            "github.com",
            "stackoverflow.com",
            "ssrn.com",
            "scholar.google.com",
        ],
        "query_prefix": "research analysis expert commentary",
    },
}


def _extract_facts(question: str, role_prompt: str, sources: list[dict[str, Any]]) -> dict[str, Any]:
    system = (
        "You are a careful research analyst. Use ONLY the provided sources. "
        "Do not invent facts or URLs. Return JSON with keys: "
        "summary (string), key_facts (array of short factual strings). "
        "Each key_fact must be directly supported by at least one source."
    )
    user = json.dumps(
        {
            "question": question,
            "role": role_prompt,
            "sources": sources,
        },
        ensure_ascii=False,
    )
    try:
        return chat_json(system, user)
    except Exception:
        # Fallback if LLM unavailable: stitch snippets
        facts = []
        for s in sources[:3]:
            snip = (s.get("snippet") or "").strip()
            if snip:
                facts.append(snip[:180])
        return {
            "summary": " ".join(facts[:2])[:500] or "Sources retrieved; LLM summarization unavailable.",
            "key_facts": facts[:5],
        }


def run_search_agent(
    agent_id: str,
    question: str,
    *,
    on_progress: ProgressCb | None = None,
) -> AgentFinding:
    spec = AGENT_SPECS[agent_id]
    name = spec["name"]

    finding = AgentFinding(
        agent_id=agent_id,  # type: ignore[arg-type]
        agent_name=name,
        role=spec["role"],
        status="searching",
    )
    if on_progress:
        on_progress("agent_start", finding.model_dump())

    query = f"{spec['query_prefix']}: {question}"

    try:
        # First try domain-restricted search (strong personality)
        results = search_web(query, include_domains=spec["domains"], depth="standard")
        # If too thin, broaden without domain filter but keep role in LLM extract
        if len(results) < 2:
            broad = search_web(query, include_domains=None, depth="standard")
            seen = {r["url"] for r in results}
            for r in broad:
                if r["url"] not in seen:
                    results.append(r)
                if len(results) >= 6:
                    break

        extracted = _extract_facts(question, spec["prompt"], results)
        finding.summary = str(extracted.get("summary") or "")
        finding.key_facts = [str(f) for f in (extracted.get("key_facts") or [])][:8]
        finding.sources = [
            Source(title=r["title"], url=r["url"], snippet=r.get("snippet", ""))
            for r in results
        ]
        finding.status = "done"
        if on_progress:
            on_progress("agent_done", finding.model_dump())
        return finding
    except Exception as exc:  # noqa: BLE001
        finding.status = "error"
        finding.error = str(exc)
        if on_progress:
            on_progress("agent_error", finding.model_dump())
        return finding
