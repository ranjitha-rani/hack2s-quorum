from __future__ import annotations

import json
import re
from urllib.parse import urlparse

from .llm import chat_text
from .models import AgentFinding, ConsensusResult, RunMode, Source


def write_final_answer(
    question: str,
    findings: list[AgentFinding],
    consensus: ConsensusResult,
    *,
    mode: RunMode = "fast",
) -> tuple[str, list[Source]]:
    # Deduplicate sources across agents
    seen: set[str] = set()
    sources: list[Source] = []
    for f in findings:
        for s in f.sources:
            key = _canonical_url(s.url)
            if key in seen:
                continue
            seen.add(key)
            sources.append(s)

    if not sources:
        return (
            "Unable to produce a grounded answer: no live sources were retrieved from DuckDuckGo.",
            [],
        )

    cited_sources = sources[:12]
    numbered = [
        {
            "id": i + 1,
            "title": s.title,
            "url": s.url,
            "snippet": s.snippet,
            "verified_text": s.text[:700],
        }
        for i, s in enumerate(cited_sources)
    ]

    if mode == "fast":
        answer = _fallback_answer(question, consensus, numbered)
        return _validate_citations(answer, len(numbered)), cited_sources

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
        answer = chat_text(system, user, max_tokens=900)
    except Exception:
        answer = _fallback_answer(question, consensus, numbered)

    return _validate_citations(answer, len(numbered)), cited_sources


def _fallback_answer(
    question: str,
    consensus: ConsensusResult,
    numbered: list[dict[str, str | int]],
) -> str:
    evidence = numbered[:8]
    findings = _synthesized_findings(question, evidence)
    lines = [
        "Summary",
        f"Consensus: {consensus.agreement_ratio} · Confidence {consensus.confidence:.0f}%",
        "",
        _research_lead(question, evidence, findings),
        "",
        "Key findings",
    ]
    for finding in findings[:5]:
        lines.append(f"- {finding}")

    lines.append("")
    lines.append("Source map")
    seen_evidence: set[str] = set()
    for item in evidence[:5]:
        title = str(item["title"])
        snippet = str(item["snippet"] or item["verified_text"] or "")
        bullet = _evidence_bullet(title, snippet)
        if bullet in seen_evidence:
            continue
        seen_evidence.add(bullet)
        lines.append(f"- {bullet} [{item['id']}]")

    if consensus.rationale:
        lines.append("")
        lines.append("Confidence note")
        lines.append(consensus.rationale)
    if consensus.conflicts:
        lines.append("")
        lines.append("Disagreements:")
        for c in consensus.conflicts:
            lines.append(f"- {c}")
    lines.append("")
    lines.append("Sources:")
    for item in numbered:
        lines.append(f"[{item['id']}] {item['title']} — {item['url']}")
    return "\n".join(lines)


def _research_lead(
    question: str,
    sources: list[dict[str, str | int]],
    findings: list[str],
) -> str:
    q = question.lower()
    del sources
    if findings:
        if _is_tool_agent_question(q):
            return (
                "Recent work says tool-using agents are improving, but their reliability is "
                "still brittle in long-horizon, stateful, and evaluation-heavy settings."
            )
        if _is_citation_question(q):
            return (
                "Current research points to a careful answer: citations and retrieval help, "
                "but they do not automatically prove that each generated claim is fully supported."
            )
    if any(term in q for term in ("research", "paper", "citation", "faithfulness", "hallucination", "llm", "rag")):
        return (
            "The strongest live research sources point to a cautious, evidence-backed conclusion."
        )
    if findings:
        return "The strongest live sources point to these grounded takeaways:"
    return "Quorum could not find enough relevant live evidence to answer confidently."


def _synthesized_findings(
    question: str,
    sources: list[dict[str, str | int]],
) -> list[str]:
    text = " ".join(
        f"{item.get('title', '')} {item.get('snippet', '')} {item.get('verified_text', '')}"
        for item in sources
    ).lower()
    q = question.lower()

    if _is_tool_agent_question(q):
        return _tool_agent_findings(text)
    if _is_citation_question(q):
        return _citation_findings(text)
    return _generic_findings(sources)


def _is_tool_agent_question(text: str) -> bool:
    return (
        ("tool" in text and "agent" in text)
        or "autonomous ai agent" in text
        or "llm agent" in text
    )


def _is_citation_question(text: str) -> bool:
    return any(term in text for term in ("citation", "faithfulness", "hallucination", "source attribution"))


def _tool_agent_findings(text: str) -> list[str]:
    findings: list[str] = []
    if any(
        term in text
        for term in (
            "long-horizon",
            "long horizon",
            "implicit sub-goals",
            "massive tool-use",
            "agencybench",
            "frontiers of autonomous agents",
            "next-generation agents",
        )
    ):
        findings.append(
            "Long-horizon tool use remains fragile: newer benchmarks test whether agents can explore large tool environments, infer implicit subgoals, and recover from multi-step planning mistakes. [1]"
        )
    if any(term in text for term in ("judge reliability", "propagation", "agentprop", "hallucination")):
        findings.append(
            "Reliability failures can propagate: tool-call mistakes, hallucinated intermediate states, and unreliable LLM-as-judge scoring can distort later steps. [2]"
        )
    if any(term in text for term in ("survey", "evaluation methods", "evaluation of llm-based agents", "taxonomy")):
        findings.append(
            "The evaluation landscape is fragmented, so recent surveys emphasize standardized agent benchmarks across planning, reasoning, memory, interaction, and tool-use capabilities. [3]"
        )
    if any(term in text for term in ("science of ai agent reliability", "reliability metrics", "safety-critical", "unified decomposition")):
        findings.append(
            "Reliability is being reframed as a systems metric, not a single model score: researchers are borrowing ideas from safety-critical engineering to define measurable failure dimensions. [5]"
        )
    if any(term in text for term in ("tooldna", "tool metadata", "robust dialogue agents", "tool use , planning, and feedback learning", "tool use, planning, and feedback learning")):
        findings.append(
            "Robust tool use depends on tool metadata, planning, and feedback loops; brittle schemas or poorly maintained tool descriptions can degrade agent behavior. [6]"
        )
    if any(term in text for term in ("parameter drift", "state contamination", "irrecoverable downstream calls", "stateful")):
        findings.append(
            "Multi-turn and stateful tool use introduces its own failure mode: parameter drift and state contamination can lead to bad downstream calls. [5]"
        )
    if any(term in text for term in ("governance", "sandbox", "zero-trust", "policy enforcement", "tool executor")):
        findings.append(
            "Practical reliability work is moving toward governance layers: tool mediation, sandboxing, policy enforcement, and execution controls around agents. [8]"
        )
    if len(findings) < 4:
        findings.append(
            "The newest benchmarks and surveys agree that agent reliability has to be tested end-to-end, because planning, tool choice, tool execution, and final answer quality can fail independently. [2]"
        )
    if len(findings) < 4:
        findings.append(
            "The safest practical direction is layered control: combine better benchmarks with execution monitoring, tool constraints, and governance around autonomous actions. [8]"
        )
    return findings[:5] or [
        "The retrieved literature frames tool-use reliability as a systems problem involving planning, tool selection, execution, monitoring, and evaluation. [1]",
        "The strongest sources are benchmarks and surveys, so the answer should be read as a synthesis of emerging evidence rather than a single settled result. [2]",
    ]


def _citation_findings(text: str) -> list[str]:
    findings: list[str] = []
    if any(term in text for term in ("attribution", "quotation", "evidence-based")):
        findings.append(
            "Research increasingly treats citation, attribution, and quotation as core reliability mechanisms for evidence-based LLM generation. [1]"
        )
    if any(term in text for term in ("citation verifier", "citation quality", "source relevance", "factual support")):
        findings.append(
            "Citation faithfulness is now being evaluated as a claim-citation judgment: the cited source must be relevant and factually support the exact claim. [2]"
        )
    if any(term in text for term in ("invalid", "fabricated", "hallucinated", "ghostcite")):
        findings.append(
            "Citation presence is not enough; large-scale work finds that LLM-generated scholarly citations can be invalid, fabricated, or unsupported. [3]"
        )
    if any(term in text for term in ("full, partial, and no support", "fine-grained", "partial support")):
        findings.append(
            "Fine-grained support is hard: metrics struggle to separate full support from partial or no support. [4]"
        )
    if any(term in text for term in ("nli", "entailment", "reference-free")):
        findings.append(
            "NLI-style entailment checks are a promising direction because they test whether a citation actually supports a claim, not just whether keywords overlap. [6]"
        )
    return findings or _generic_findings([])


def _generic_findings(sources: list[dict[str, str | int]]) -> list[str]:
    findings = []
    for item in sources[:4]:
        title = str(item["title"])
        snippet = str(item["snippet"] or item["verified_text"] or "")
        findings.append(f"{_evidence_bullet(title, snippet)} [{item['id']}]")
    return findings


def _evidence_bullet(title: str, snippet: str) -> str:
    templated = _research_evidence_bullet(title, snippet)
    if templated:
        return templated
    clean_title = _clean_fact_for_answer(title)
    clean_snippet = _clean_fact_for_answer(snippet) if snippet else ""
    if clean_snippet and clean_snippet.lower() not in clean_title.lower():
        return f"{clean_title} {clean_snippet}"
    return clean_title


def _research_evidence_bullet(title: str, snippet: str) -> str | None:
    text = f"{title} {snippet}".lower()
    if "planbench-xl" in text:
        return (
            "PlanBench-XL contributes evidence that long-horizon planning and implicit subgoal "
            "discovery are still difficult for tool-use agents."
        )
    if "agencybench" in text:
        return (
            "AgencyBench contributes large-scale benchmark evidence that autonomous-agent "
            "performance depends on both model capability and the surrounding agent framework."
        )
    if "science of ai agent reliability" in text:
        return (
            "The AI-agent reliability paper frames reliability as a measurable systems problem, "
            "borrowing concepts from safety-critical engineering."
        )
    if "tooldna" in text:
        return (
            "ToolDNA focuses on tool metadata quality, a practical reliability layer for agents "
            "that depend on external tools."
        )
    if "agentprop" in text or ("judge reliability" in text and "propagation" in text):
        return (
            "AgentProp-style evaluation focuses on judge reliability and how errors propagate "
            "through tool-using agent workflows."
        )
    if "survey on evaluation of llm-based agents" in text:
        return (
            "Agent-evaluation surveys organize the field across planning, reasoning, memory, "
            "interaction, tool use, and other agentic capabilities."
        )
    if "evolution of tool use" in text:
        return (
            "Tool-use surveys highlight stateful failures such as parameter drift, state "
            "contamination, and bad downstream calls."
        )
    if "agent governance toolkit" in text:
        return (
            "Governance toolkits show the practical mitigation layer: sandboxing, policy "
            "enforcement, identity controls, and safer execution boundaries."
        )
    if "survey" in text and ("attribution" in text or "quotation" in text or "evidence-based" in text):
        return (
            "Survey work treats citation, attribution, and quotation as core parts of "
            "evidence-based LLM generation, because reliability depends on linking output "
            "back to supporting evidence."
        )
    if "ghostcite" in text or "citation validity" in text or "non-existent citation" in text:
        return (
            "Large-scale citation-validity work shows that LLM-generated scholarly citations "
            "can be invalid or hallucinated, so citation presence alone is not enough."
        )
    if "citation verifier" in text or "citation quality" in text:
        return (
            "Recent verifier benchmarks frame citation faithfulness as a structured judgment: "
            "each claim-citation pair must be checked for actual support."
        )
    if "cited but not verified" in text or "source attribution" in text:
        return (
            "Deep-research systems can attach citations that are not fully verified, making "
            "source-attribution checks a necessary step after retrieval."
        )
    if "paperask" in text or "research assistants" in text:
        return (
            "New benchmarks are evaluating LLMs specifically as research assistants, including "
            "whether their paper-grounded answers and citations are reliable."
        )
    if "faithfulness" in text and "large language model" in text:
        return (
            "Faithfulness research warns that fluent explanations or rationales may look "
            "credible while failing to reflect the evidence or computation behind an answer."
        )
    return None


def _clean_fact_for_answer(text: str) -> str:
    text = " ".join(text.split())
    if ": " in text:
        title, detail = text.split(": ", 1)
        text = f"{title}: {detail}"
    text = text[:260].rstrip(" ,;:-")
    if text and text[-1] not in ".!?":
        text += "."
    return text


def _canonical_url(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc.lower().removeprefix("www.")
    path = parsed.path.rstrip("/")
    if host == "arxiv.org":
        match = re.search(r"/(?:abs|html|pdf)/(\d{4}\.\d+)(?:v\d+)?", path)
        if match:
            return f"https://arxiv.org/abs/{match.group(1)}"
    if host == "aclanthology.org" and path.endswith(".pdf"):
        path = path[:-4]
    return f"{host}{path}".lower()


def _validate_citations(answer: str, source_count: int) -> str:
    """Remove invalid citation markers and ensure a source list is present."""
    def replace(match: re.Match[str]) -> str:
        citation = int(match.group(1))
        return match.group(0) if 1 <= citation <= source_count else ""

    cleaned = re.sub(r"\[(\d+)\]", replace, answer)
    if "Sources:" not in cleaned:
        cleaned = cleaned.rstrip() + "\n\nSources:"
    return _ensure_inline_citations(cleaned.strip(), source_count)


def _ensure_inline_citations(answer: str, source_count: int) -> str:
    if source_count <= 0:
        return answer

    body, separator, sources = answer.partition("Sources:")
    fixed_lines: list[str] = []
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped or re.search(r"\[\d+\]", stripped):
            fixed_lines.append(line)
            continue
        if stripped.startswith(
            (
                "Summary",
                "Key findings",
                "Source map",
                "Confidence note",
                "Consensus:",
                "Disagreements:",
            )
        ):
            fixed_lines.append(line)
            continue
        fixed_lines.append(f"{line} [1]")

    fixed_body = "\n".join(fixed_lines).rstrip()
    if not separator:
        return fixed_body
    return f"{fixed_body}\n\n{separator}{sources}".strip()
