from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError, as_completed
import os
import time
from typing import Any, Callable, Iterator

from .consensus import build_consensus
from .models import AgentFinding, ProgressEvent, QuorumAnswer, RunMode
from .search_agents import AGENT_SPECS
from .search_agents import run_search_agent
from .writer import write_final_answer

ProgressCb = Callable[[ProgressEvent], None]
_CACHE: dict[tuple[str, RunMode], tuple[float, QuorumAnswer]] = {}


def _cache_ttl() -> int:
    try:
        return max(0, int(os.getenv("QUORUM_CACHE_TTL_SECONDS", "900")))
    except ValueError:
        return 900


def _cache_key(question: str, mode: RunMode) -> tuple[str, RunMode]:
    return (" ".join(question.lower().split()), mode)


def _agent_timeout() -> int:
    try:
        return max(20, int(os.getenv("QUORUM_AGENT_TIMEOUT_SECONDS", "75")))
    except ValueError:
        return 75


def _get_cached(question: str, mode: RunMode) -> QuorumAnswer | None:
    ttl = _cache_ttl()
    if ttl <= 0:
        return None
    item = _CACHE.get(_cache_key(question, mode))
    if not item:
        return None
    created, answer = item
    if time.time() - created > ttl:
        _CACHE.pop(_cache_key(question, mode), None)
        return None
    return answer


def _put_cached(question: str, mode: RunMode, answer: QuorumAnswer) -> None:
    if _cache_ttl() > 0 and answer.sources:
        _CACHE[_cache_key(question, mode)] = (time.time(), answer)


def run_quorum(
    question: str,
    *,
    mode: RunMode = "fast",
    on_progress: ProgressCb | None = None,
) -> QuorumAnswer:
    """Run Alpha/Bravo/Charlie in parallel → consensus → writer."""

    def emit(event_type: str, message: str = "", data: dict[str, Any] | None = None) -> None:
        if on_progress:
            on_progress(
                ProgressEvent(type=event_type, message=message, data=data or {})  # type: ignore[arg-type]
            )

    cached = _get_cached(question, mode)
    if cached:
        emit("status", "Returning cached grounded answer…")
        emit("done", "Complete", cached.model_dump())
        return cached

    emit("status", f"Searching with three independent DuckDuckGo-backed agents ({mode} mode)…")

    findings = []
    agent_ids = ["alpha", "bravo", "charlie"]

    def _run(aid: str):
        return run_search_agent(
            aid,
            question,
            mode=mode,
            on_progress=lambda t, d: emit(t, data=d),
        )

    pool = ThreadPoolExecutor(max_workers=3)
    futures = {pool.submit(_run, aid): aid for aid in agent_ids}
    results = {}
    try:
        for fut in as_completed(futures, timeout=_agent_timeout()):
            aid = futures[fut]
            results[aid] = fut.result()
    except TimeoutError:
        emit("status", "One search lane is slow; continuing with available sources…")
    finally:
        for fut, aid in futures.items():
            if fut.done() and aid not in results:
                try:
                    results[aid] = fut.result()
                except Exception as exc:  # noqa: BLE001
                    results[aid] = _timeout_finding(aid, str(exc))
            elif not fut.done():
                fut.cancel()
                results[aid] = _timeout_finding(aid, f"Timed out after {_agent_timeout()} seconds")
                emit("agent_error", data=results[aid].model_dump())
        pool.shutdown(wait=False, cancel_futures=True)

    findings = [results[aid] for aid in agent_ids]

    emit("status", "Building consensus…")
    consensus = build_consensus(question, findings, mode=mode)
    emit("consensus", "Consensus ready", consensus.model_dump())

    emit("status", "Writing cited final answer…")
    answer, sources = write_final_answer(question, findings, consensus, mode=mode)
    emit("answer", "Answer ready", {"answer": answer, "sources": [s.model_dump() for s in sources]})

    result = QuorumAnswer(
        question=question,
        mode=mode,
        agents=findings,
        consensus=consensus,
        answer=answer,
        sources=sources,
    )
    _put_cached(question, mode, result)
    emit("done", "Complete", result.model_dump())
    return result


def _timeout_finding(agent_id: str, error: str) -> AgentFinding:
    spec = AGENT_SPECS[agent_id]
    return AgentFinding(
        agent_id=agent_id,  # type: ignore[arg-type]
        agent_name=spec["name"],
        role=spec["role"],
        status="error",
        error=error,
    )


def run_quorum_events(question: str, mode: RunMode = "fast") -> Iterator[ProgressEvent]:
    """Generator that yields progress events then finishes."""
    queue: list[ProgressEvent] = []

    def on_progress(event: ProgressEvent) -> None:
        queue.append(event)

    # For streaming over SSE we run sync and yield collected events;
    # main.py uses a thread-friendly queue for true incremental SSE.
    result = run_quorum(question, mode=mode, on_progress=on_progress)
    for event in queue:
        yield event
    # ensure done payload includes full result if missing
    if not any(e.type == "done" for e in queue):
        yield ProgressEvent(type="done", message="Complete", data=result.model_dump())
