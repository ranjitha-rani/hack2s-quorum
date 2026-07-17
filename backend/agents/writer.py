from __future__ import annotations

import json

from .llm import chat_text
from .models import AgentFinding, ConsensusResult, Source


def write_final_answer(
    question: str,
    findings: list[AgentFinding],
    consensus: ConsensusResult,
) -> tuple[str, list[Source]]:
    # Deduplicate sources across agents
    seen: set[str] = set()
    sources: list[Source] = []
    for f in findings:
        for s in f.sources:
            if s.url in seen:
                continue
            seen.add(s.url)
            sources.append(s)

    if not sources:
        return (
            "Unable to produce a grounded answer: no live sources were retrieved from DuckDuckGo.",
            [],
        )

    numbered = [
        {"id": i + 1, "title": s.title, "url": s.url, "snippet": s.snippet}
        for i, s in enumerate(sources[:12])
    ]

    system = (
        "You write the FINAL user-facing answer for Quorum, a consensus research assistant. "
        "Rules:\n"
        "1. Only use facts supported by the provided sources.\n"
        "2. Cite claims with [n] markers matching source ids.\n"
        "3. If agents disagree, explicitly mention the disagreement.\n"
        "4. Do not invent URLs, papers, quotes, or statistics.\n"
        "5. Be concise (3-8 short paragraphs or bullets).\n"
        "6. End with a blank line then 'Sources:' listing [n] title — url"
    )
    user = json.dumps(
        {
            "question": question,
            "consensus": consensus.model_dump(),
            "agent_findings": [
                {
                    "agent": f.agent_name,
                    "role": f.role,
                    "summary": f.summary,
                    "key_facts": f.key_facts,
                }
                for f in findings
                if f.status == "done"
            ],
            "sources": numbered,
        },
        ensure_ascii=False,
    )

    try:
        answer = chat_text(system, user)
    except Exception:
        lines = [
            f"Consensus: {consensus.agreement_ratio} · Confidence {consensus.confidence:.0f}%",
            "",
            consensus.rationale or "Grounded summary from DuckDuckGo sources:",
            "",
        ]
        for fact in consensus.overlapping_facts[:6]:
            lines.append(f"- {fact}")
        if consensus.conflicts:
            lines.append("")
            lines.append("Disagreements:")
            for c in consensus.conflicts:
                lines.append(f"- {c}")
        lines.append("")
        lines.append("Sources:")
        for item in numbered:
            lines.append(f"[{item['id']}] {item['title']} — {item['url']}")
        answer = "\n".join(lines)

    return answer, sources
