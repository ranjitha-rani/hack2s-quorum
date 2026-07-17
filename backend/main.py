from __future__ import annotations

import json
import queue
import threading
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from agents.models import ProgressEvent
from agents.pipeline import run_quorum
import os

load_dotenv()

app = FastAPI(
    title="Quorum",
    description="Consensus-based AI research assistant — DuckDuckGo grounded, RocketRide deployable",
    version="1.0.0",
)

origins = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "quorum"}


@app.post("/api/ask")
def ask(body: AskRequest) -> dict[str, Any]:
    try:
        result = run_quorum(body.question.strip())
        return result.model_dump()
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Quorum failed: {exc}") from exc


@app.post("/api/ask/stream")
async def ask_stream(body: AskRequest) -> EventSourceResponse:
    """SSE stream of agent progress for the demo UI."""
    q: queue.Queue[ProgressEvent | None] = queue.Queue()
    question = body.question.strip()

    def worker() -> None:
        try:
            run_quorum(question, on_progress=lambda e: q.put(e))
        except Exception as exc:  # noqa: BLE001
            q.put(
                ProgressEvent(
                    type="error",
                    message=str(exc),
                    data={"error": str(exc)},
                )
            )
        finally:
            q.put(None)

    threading.Thread(target=worker, daemon=True).start()

    async def event_generator():
        while True:
            event = await _async_get(q)
            if event is None:
                break
            yield {
                "event": event.type,
                "data": json.dumps(
                    {"message": event.message, "data": event.data},
                    ensure_ascii=False,
                ),
            }

    return EventSourceResponse(event_generator())


async def _async_get(q: queue.Queue):
    import asyncio

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, q.get)


# RocketRide / webhook-friendly entry: POST {"text": "..."} or {"question": "..."}
@app.post("/webhook/quorum")
def webhook_quorum(payload: dict[str, Any]) -> dict[str, Any]:
    question = (
        payload.get("question")
        or payload.get("text")
        or payload.get("query")
        or ""
    )
    if isinstance(question, dict):
        question = question.get("text") or question.get("content") or ""
    question = str(question).strip()
    if len(question) < 3:
        raise HTTPException(status_code=400, detail="Provide question/text")
    result = run_quorum(question)
    return {
        "answer": result.answer,
        "consensus": result.consensus.model_dump(),
        "sources": [s.model_dump() for s in result.sources],
        "agents": [a.model_dump() for a in result.agents],
    }
