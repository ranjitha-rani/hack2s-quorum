from __future__ import annotations

import json

from .llm import chat_json
from .models import AgentFinding, ConsensusResult


def build_consensus(question: str, findings: list[AgentFinding]) -> ConsensusResult:
    successful = [f for f in findings if f.status == "done" and (f.key_facts or f.summary)]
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
        data = chat_json(system, json.dumps(payload, ensure_ascii=False))
        confidence = float(data.get("confidence", 50))
        confidence = max(0.0, min(100.0, confidence))
        agree = bool(data.get("agree", ok == total))
        return ConsensusResult(
            agree=agree,
            agreement_ratio=f"{ok}/{total}",
            confidence=confidence,
            overlapping_facts=[str(x) for x in data.get("overlapping_facts", [])][:10],
            conflicts=[str(x) for x in data.get("conflicts", [])][:10],
            rationale=str(data.get("rationale") or ""),
        )
    except Exception:
        # Heuristic fallback without LLM
        all_facts = []
        for f in successful:
            all_facts.extend(f.key_facts)
        confidence = round(100.0 * ok / total, 1) if total else 0.0
        return ConsensusResult(
            agree=ok == total,
            agreement_ratio=f"{ok}/{total}",
            confidence=confidence,
            overlapping_facts=all_facts[:5],
            conflicts=[] if ok == total else ["Partial agent coverage; treat answer cautiously."],
            rationale="Heuristic quorum based on successful DuckDuckGo-backed agents.",
        )
