from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Iterator

from .consensus import build_consensus
from .models import ProgressEvent, QuorumAnswer
from .search_agents import run_search_agent
from .writer import write_final_answer

ProgressCb = Callable[[ProgressEvent], None]


def run_quorum(
    question: str,
    *,
    on_progress: ProgressCb | None = None,
) -> QuorumAnswer:
    """Run Alpha/Bravo/Charlie in parallel → consensus → writer."""

    def emit(event_type: str, message: str = "", data: dict[str, Any] | None = None) -> None:
        if on_progress:
            on_progress(
                ProgressEvent(type=event_type, message=message, data=data or {})  # type: ignore[arg-type]
            )

    emit("status", "Searching with three independent DuckDuckGo-backed agents…")

    findings = []
    agent_ids = ["alpha", "bravo", "charlie"]

    def _run(aid: str):
        return run_search_agent(
            aid,
            question,
            on_progress=lambda t, d: emit(t, data=d),
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(_run, aid): aid for aid in agent_ids}
        results = {}
        for fut in as_completed(futures):
            aid = futures[fut]
            results[aid] = fut.result()
        findings = [results[aid] for aid in agent_ids]

    emit("status", "Building consensus…")
    consensus = build_consensus(question, findings)
    emit("consensus", "Consensus ready", consensus.model_dump())

    emit("status", "Writing cited final answer…")
    answer, sources = write_final_answer(question, findings, consensus)
    emit("answer", "Answer ready", {"answer": answer, "sources": [s.model_dump() for s in sources]})

    result = QuorumAnswer(
        question=question,
        agents=findings,
        consensus=consensus,
        answer=answer,
        sources=sources,
    )
    emit("done", "Complete", result.model_dump())
    return result


def run_quorum_events(question: str) -> Iterator[ProgressEvent]:
    """Generator that yields progress events then finishes."""
    queue: list[ProgressEvent] = []

    def on_progress(event: ProgressEvent) -> None:
        queue.append(event)

    # For streaming over SSE we run sync and yield collected events;
    # main.py uses a thread-friendly queue for true incremental SSE.
    result = run_quorum(question, on_progress=on_progress)
    for event in queue:
        yield event
    # ensure done payload includes full result if missing
    if not any(e.type == "done" for e in queue):
        yield ProgressEvent(type="done", message="Complete", data=result.model_dump())
