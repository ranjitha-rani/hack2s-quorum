from __future__ import annotations

import json
from urllib.parse import urlparse

from .llm import chat_json
from .models import AgentFinding, ConsensusResult, RunMode


def _heuristic_consensus(
    findings: list[AgentFinding],
    total: int,
    *,
    mode: RunMode = "fast",
) -> ConsensusResult:
    successful = [
        f
        for f in findings
        if f.status == "done" and f.sources and (f.key_facts or f.summary)
    ]
    ok = len(successful)
    all_facts = []
    for f in successful:
        all_facts.extend(f.key_facts)
    coverage = ok / total if total else 0.0
    source_count = sum(len(f.sources) for f in successful)
    source_depth = min(source_count, total * 4) / max(total * 4, 1)
    fact_depth = sum(1 for f in successful if len(f.key_facts) >= 2) / total if total else 0.0
    hosts = {
        urlparse(s.url).netloc.lower().removeprefix("www.")
        for f in successful
        for s in f.sources
        if s.url
    }
    diversity = min(len(hosts), 6) / 6
    confidence = round(
        100.0 * (0.46 * coverage + 0.22 * source_depth + 0.17 * diversity + 0.15 * fact_depth),
        1,
    )
    if ok == total:
        confidence = min(confidence, 90.0 if mode == "fast" else 94.0)
    else:
        confidence = min(confidence, 78.0)
    return ConsensusResult(
        agree=ok >= 2,
        agreement_ratio=f"{ok}/{total}",
        confidence=confidence,
        overlapping_facts=all_facts[:5],
        conflicts=[] if ok == total else ["Partial agent coverage; treat answer cautiously."],
        rationale=(
            "Confidence reflects agent coverage, number of relevant sources, source diversity, "
            "and whether each lane produced usable findings."
        ),
    )


def build_consensus(
    question: str,
    findings: list[AgentFinding],
    *,
    mode: RunMode = "fast",
) -> ConsensusResult:
    successful = [
        f
        for f in findings
        if f.status == "done" and f.sources and (f.key_facts or f.summary)
    ]
    total = len(findings)
    ok = len(successful)

    if ok == 0:
        return ConsensusResult(
            agree=False,
            agreement_ratio=f"0/{total}",
            confidence=0.0,
            overlapping_facts=[],
            conflicts=["All search agents failed or returned no facts."],
            rationale="No grounded evidence available from DuckDuckGo-backed agents.",
        )

    if ok < 2:
        return _heuristic_consensus(findings, total, mode=mode)

    if mode == "fast":
        return _heuristic_consensus(findings, total, mode=mode)

    payload = {
        "question": question,
        "agents": [
            {
                "id": f.agent_id,
                "name": f.agent_name,
                "role": f.role,
                "summary": f.summary,
                "key_facts": f.key_facts,
                "source_urls": [s.url for s in f.sources],
            }
            for f in successful
        ],
    }

    system = (
        "You are a consensus engine inspired by distributed systems quorum voting. "
        "Compare independent agent findings grounded in live web sources. "
        "Return JSON with keys: "
        "agree (bool), confidence (0-100 number), overlapping_facts (string[]), "
        "conflicts (string[]), rationale (string). "
        "agree=true only if a clear majority of agents support the same core facts. "
        "Do not invent facts. Conflicts must quote which agents disagree and on what."
    )

    try:
        data = chat_json(system, json.dumps(payload, ensure_ascii=False), max_tokens=500)
        confidence = float(data.get("confidence", 50))
        confidence = max(0.0, min(100.0, confidence, 100.0 * ok / total))
        agree = bool(data.get("agree", ok == total)) and ok >= 2
        return ConsensusResult(
            agree=agree,
            agreement_ratio=f"{ok}/{total}",
            confidence=confidence,
            overlapping_facts=[str(x) for x in data.get("overlapping_facts", [])][:10],
            conflicts=[str(x) for x in data.get("conflicts", [])][:10],
            rationale=str(data.get("rationale") or ""),
        )
    except Exception:
        return _heuristic_consensus(findings, total, mode=mode)
