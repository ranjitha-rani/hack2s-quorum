from __future__ import annotations

import json
import re
from datetime import date
from typing import Any, Callable
from urllib.parse import urlparse

from .search_client import fetch_page_source, fetch_page_text, search_web
from .llm import chat_json
from .models import AgentFinding, RunMode, Source

ProgressCb = Callable[[str, dict[str, Any]], None]
URL_RE = re.compile(r"https?://[^\s<>)\"']+")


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
            "sec.gov",
            "fda.gov",
            "cdc.gov",
            "nist.gov",
            "ftc.gov",
            "who.int",
            "europa.eu",
        ],
        "query_prefix": "current official primary source",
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
            "cnbc.com",
            "techcrunch.com",
            "theguardian.com",
            "washingtonpost.com",
            "ft.com",
        ],
        "query_prefix": "latest news reporting dated update",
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
            "nih.gov",
            "pubmed.ncbi.nlm.nih.gov",
            "nature.com",
            "science.org",
            "brookings.edu",
            "rand.org",
        ],
        "query_prefix": "research analysis expert commentary current",
    },
}

RESEARCH_TERMS = {
    "research",
    "paper",
    "papers",
    "study",
    "studies",
    "survey",
    "benchmark",
    "benchmarks",
    "evaluation",
    "metric",
    "metrics",
    "llm",
    "llms",
    "large language model",
    "rag",
    "agent",
    "agents",
    "citation",
    "citations",
    "faithfulness",
    "hallucination",
    "hallucinations",
    "ai",
}

RESEARCH_AGENT_OVERRIDES: dict[str, dict[str, Any]] = {
    "alpha": {
        "role": "Papers & Benchmarks",
        "prompt": (
            "You prefer primary research papers, preprints, conference proceedings, "
            "benchmarks, and academic publisher pages."
        ),
        "domains": [
            "arxiv.org",
            "aclanthology.org",
            "openreview.net",
            "proceedings.mlr.press",
            "dl.acm.org",
            "ieeexplore.ieee.org",
            "semanticscholar.org",
            "papers.ssrn.com",
            "nature.com",
            "science.org",
        ],
        "query_prefix": "research paper benchmark survey",
    },
    "bravo": {
        "role": "Surveys & Analysis",
        "prompt": (
            "You prefer surveys, systematic reviews, academic analyses, and careful "
            "technical explainers that synthesize several papers."
        ),
        "domains": [
            "aclanthology.org",
            "arxiv.org",
            "dl.acm.org",
            "sciencedirect.com",
            "springer.com",
            "frontiersin.org",
            "mdpi.com",
            "research.vu.nl",
            "stanford.edu",
            "mit.edu",
        ],
        "query_prefix": "survey analysis evaluation findings",
    },
    "charlie": {
        "role": "Labs, Code & Community",
        "prompt": (
            "You prefer companion repositories, lab pages, model cards, technical reports, "
            "and practitioner resources that help verify implementation details."
        ),
        "domains": [
            "github.com",
            "huggingface.co",
            "paperswithcode.com",
            "stanford.edu",
            "mit.edu",
            "berkeley.edu",
            "openai.com",
            "anthropic.com",
            "deepmind.google",
            "microsoft.com",
        ],
        "query_prefix": "github code technical report implementation",
    },
}

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "can",
    "current",
    "does",
    "for",
    "from",
    "how",
    "in",
    "into",
    "is",
    "it",
    "latest",
    "large",
    "me",
    "model",
    "models",
    "of",
    "on",
    "or",
    "say",
    "says",
    "system",
    "systems",
    "that",
    "the",
    "their",
    "to",
    "what",
    "when",
    "where",
    "whether",
    "with",
}


def _extract_facts(question: str, role_prompt: str, sources: list[dict[str, Any]]) -> dict[str, Any]:
    if not sources:
        return {
            "summary": "",
            "key_facts": [],
        }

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
        return chat_json(system, user, max_tokens=500)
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


def _extract_facts_fast(sources: list[dict[str, Any]]) -> dict[str, Any]:
    if not sources:
        return {"summary": "", "key_facts": []}

    facts = []
    for s in sources[:4]:
        title = str(s.get("title") or "").strip()
        snippet = str(s.get("snippet") or "").strip()
        page_text = str(s.get("text") or "").strip()
        if snippet:
            facts.append(f"{title}: {snippet}"[:240] if title else snippet[:240])
        elif title:
            facts.append(title[:180])
        elif page_text:
            facts.append(_clean_page_fact(page_text))
    return {
        "summary": " ".join(facts[:2])[:500] or "Live sources retrieved.",
        "key_facts": facts[:5],
    }


def _clean_page_fact(text: str) -> str:
    text = " ".join(text.split())
    noisy = ["menu", "search", "skip to main content", "log in", "donate"]
    sentences = re.split(r"(?<=[.!?])\s+", text)
    for sentence in sentences:
        lowered = sentence.lower()
        if len(sentence) >= 60 and not any(token in lowered[:80] for token in noisy):
            return sentence[:240]
    return text[:180]


def _is_research_question(question: str) -> bool:
    lowered = question.lower()
    return any(term in lowered for term in RESEARCH_TERMS)


def _extract_urls(question: str) -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()
    for raw in URL_RE.findall(question):
        url = raw.rstrip(".,;:")
        if url not in seen:
            urls.append(url)
            seen.add(url)
    return urls[:5]


def _direct_url_results(question: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for url in _extract_urls(question):
        source = fetch_page_source(url)
        source["_direct"] = True
        results.append(source)
    return results


def _searchable_question(question: str, direct_results: list[dict[str, Any]]) -> str:
    text = URL_RE.sub(" ", question)
    text = re.sub(r"\bPrimary URL:\s*", " ", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip()
    hints: list[str] = []
    for result in direct_results:
        title = str(result.get("title") or "")
        snippet = str(result.get("snippet") or result.get("text") or "")
        if title and not title.startswith("http"):
            hints.append(title)
        elif snippet:
            hints.append(snippet[:160])
    if hints:
        direct_topic = " ".join(hints[:3])
        if any(phrase in text.lower() for phrase in ("analyze this paper", "analyze this link", "source collection")):
            return direct_topic[:1800]
        text = f"{text} {direct_topic}"
    return text[:1800] or question


def _agent_spec_for_question(agent_id: str, question: str) -> dict[str, Any]:
    spec = dict(AGENT_SPECS[agent_id])
    if _is_research_question(question):
        spec.update(RESEARCH_AGENT_OVERRIDES[agent_id])
    return spec


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9-]{2,}", text.lower())
    normalized = {w.rstrip("s") for w in words if w not in STOPWORDS}
    expansions: set[str] = set()
    if "llm" in normalized or "llms" in words:
        expansions.update({"language", "model"})
    if "rag" in normalized:
        expansions.update({"retrieval", "augmented", "generation"})
    return normalized | expansions


def _host(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""


def _is_generic_homepage(result: dict[str, Any]) -> bool:
    if result.get("_direct"):
        return False
    url = str(result.get("url") or "")
    title = str(result.get("title") or "").lower()
    parsed = urlparse(url) if url else None
    path = parsed.path.strip("/") if parsed else ""
    host = parsed.netloc.lower().removeprefix("www.") if parsed else ""
    if host == "arxiv.org" and path.startswith("list/"):
        return True
    generic_titles = [
        "breaking news",
        "latest headlines",
        "home",
        "homepage",
        "federal register :: home",
        "laws and policy",
    ]
    return (not path or path in {"technology", "news"}) and any(t in title for t in generic_titles)


def _relevance_score(question: str, result: dict[str, Any]) -> float:
    if result.get("_direct"):
        return 1000.0
    query_tokens = _tokens(question)
    haystack = " ".join(
        str(result.get(key) or "")
        for key in ("title", "snippet", "url", "text")
    )
    result_tokens = _tokens(haystack)
    if not query_tokens or not result_tokens:
        return 0.0

    overlap = query_tokens & result_tokens
    score = float(len(overlap))
    title_tokens = _tokens(str(result.get("title") or ""))
    score += 1.4 * len(query_tokens & title_tokens)

    lowered = haystack.lower()
    for phrase in re.findall(r"[a-zA-Z][a-zA-Z0-9-]+(?:\s+[a-zA-Z][a-zA-Z0-9-]+)+", question.lower()):
        phrase_words = [w for w in phrase.split() if w not in STOPWORDS]
        if len(phrase_words) >= 2 and " ".join(phrase_words) in lowered:
            score += 2.5

    trusted_research_hosts = (
        "arxiv.org",
        "aclanthology.org",
        "openreview.net",
        "proceedings.mlr.press",
        "dl.acm.org",
        "ieeexplore.ieee.org",
        "semanticscholar.org",
        "github.com",
    )
    if _is_research_question(question) and _host(str(result.get("url") or "")).endswith(trusted_research_hosts):
        score += 1.5

    if _is_generic_homepage(result):
        score -= 4.0
    return score


def _rank_relevant_results(
    question: str,
    results: list[dict[str, Any]],
    *,
    limit: int,
) -> list[dict[str, Any]]:
    ranked = [
        (result, _relevance_score(question, result))
        for result in results
        if not _is_generic_homepage(result)
    ]
    ranked.sort(key=lambda item: item[1], reverse=True)
    threshold = 3.0 if _is_research_question(question) else 2.0
    relevant = [result for result, score in ranked if score >= threshold]
    return relevant[:limit]


def _attach_page_text(results: list[dict[str, Any]], *, count: int) -> list[dict[str, Any]]:
    for item in results[:count]:
        if item.get("_direct") and item.get("text"):
            continue
        item["text"] = fetch_page_text(str(item.get("url") or ""))
    return results


def _merge_results(primary: list[dict[str, Any]], secondary: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in [*primary, *secondary]:
        url = str(item.get("url") or "")
        if not url or url in seen:
            continue
        seen.add(url)
        merged.append(item)
    return merged


def run_search_agent(
    agent_id: str,
    question: str,
    *,
    mode: RunMode = "fast",
    on_progress: ProgressCb | None = None,
) -> AgentFinding:
    spec = _agent_spec_for_question(agent_id, question)
    name = spec["name"]

    finding = AgentFinding(
        agent_id=agent_id,  # type: ignore[arg-type]
        agent_name=name,
        role=spec["role"],
        status="searching",
    )
    if on_progress:
        on_progress("agent_start", finding.model_dump())

    direct_results = _direct_url_results(question)
    search_question = _searchable_question(question, direct_results)
    current_year = date.today().year
    query = f"{spec['query_prefix']} {current_year}: {search_question}"

    try:
        max_results = 4 if mode == "fast" else 6
        search_limit = max_results * 3
        page_fetches = 2 if mode == "fast" else 4

        # First try domain-restricted search (strong personality)
        raw_results = search_web(
            query,
            include_domains=spec["domains"],
            depth="standard",
            max_results=search_limit,
        )
        if len(raw_results) < 4:
            simpler = search_web(
                search_question,
                include_domains=spec["domains"],
                depth="standard",
                max_results=search_limit,
            )
            seen = {r["url"] for r in raw_results}
            for r in simpler:
                if r["url"] not in seen:
                    raw_results.append(r)
                if len(raw_results) >= search_limit:
                    break

        raw_results = _merge_results(direct_results, raw_results)
        results = _rank_relevant_results(search_question, raw_results, limit=max_results)

        # If too thin, broaden without a domain filter but still relevance-rank hard.
        if len(results) < 2:
            broad_queries = [
                query,
                f"{search_question} arxiv OR ACL Anthology OR OpenReview",
                f"{search_question} survey benchmark evaluation",
            ] if _is_research_question(search_question) else [query, search_question]
            seen = {r["url"] for r in raw_results}
            for broad_query in broad_queries:
                broad = search_web(
                    broad_query,
                    include_domains=None,
                    depth="standard",
                    max_results=search_limit,
                )
                for r in broad:
                    if r["url"] not in seen:
                        raw_results.append(r)
                        seen.add(r["url"])
                raw_results = _merge_results(direct_results, raw_results)
                results = _rank_relevant_results(search_question, raw_results, limit=max_results)
                if len(results) >= 2:
                    break

        if not results and raw_results:
            # Keep the best single weak source visible as an error context rather than fabricating success.
            ranked = sorted(
                raw_results,
                key=lambda r: _relevance_score(search_question, r),
                reverse=True,
            )
            seen = set()
            for r in ranked:
                if r["url"] not in seen and not _is_generic_homepage(r):
                    seen.add(r["url"])
                    results.append(r)
                if len(results) >= 1:
                    break

        if not results:
            raise RuntimeError("DuckDuckGo returned no relevant sources for this agent.")

        results = _attach_page_text(results, count=page_fetches)
        results = _rank_relevant_results(search_question, results, limit=max_results)
        if not results:
            raise RuntimeError("No relevant sources survived page verification.")

        # Do one final broad pass if page text revealed that only one result is truly on-topic.
        if len(results) < 2:
            broad = search_web(
                f"{search_question} research paper citation evidence source support",
                include_domains=None,
                depth="standard",
                max_results=search_limit,
            )
            seen = {r["url"] for r in results}
            for r in broad:
                if r["url"] not in seen:
                    results.append(r)
                    seen.add(r["url"])
                if len(results) >= max_results:
                    break
            results = _attach_page_text(results, count=page_fetches)
            results = _rank_relevant_results(search_question, results, limit=max_results)

        if not results:
            raise RuntimeError("No relevant DuckDuckGo sources survived filtering.")

        extracted = (
            _extract_facts_fast(results)
            if mode == "fast"
            else _extract_facts(search_question, spec["prompt"], results)
        )
        finding.summary = str(extracted.get("summary") or "")
        finding.key_facts = [str(f) for f in (extracted.get("key_facts") or [])][:8]
        finding.sources = [
            Source(
                title=r["title"],
                url=r["url"],
                snippet=r.get("snippet", "")[:400],
                text=r.get("text", "")[:1200],
            )
            for r in results
        ]
        if not finding.sources:
            raise RuntimeError("No grounded sources survived normalization.")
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
