from __future__ import annotations

import json
import queue
import threading
from io import BytesIO
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from agents.models import ProgressEvent, RunMode
from agents.consensus import build_consensus
from agents.models import AgentFinding
from agents.pdf_analyzer import analyze_pdf
from agents.pipeline import run_quorum
from agents.search_agents import run_search_agent
from agents.writer import write_final_answer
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
    question: str = Field(..., min_length=3, max_length=12000)
    mode: RunMode = "fast"


class PdfExtractResponse(BaseModel):
    filename: str
    pages: int
    text: str


class PdfAnalyzeResponse(BaseModel):
    question: str
    mode: str
    agents: list[dict[str, Any]]
    consensus: dict[str, Any]
    answer: str
    sources: list[dict[str, Any]]
    raw: dict[str, Any]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "quorum"}


@app.post("/api/pdf/extract")
async def extract_pdf(file: UploadFile = File(...)) -> PdfExtractResponse:
    filename, pages, text = await _extract_pdf_upload(file)
    return PdfExtractResponse(filename=filename, pages=pages, text=text)


@app.post("/api/pdf/analyze")
async def analyze_pdf_upload(file: UploadFile = File(...)) -> PdfAnalyzeResponse:
    filename, pages, text = await _extract_pdf_upload(file)
    return PdfAnalyzeResponse(**analyze_pdf(filename, pages, text))


async def _extract_pdf_upload(file: UploadFile) -> tuple[str, int, str]:
    filename = file.filename or "uploaded.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Upload a PDF file")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="PDF upload was empty")
    if len(data) > 12_000_000:
        raise HTTPException(status_code=413, detail="PDF is too large for the demo upload path")

    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise HTTPException(
            status_code=500,
            detail="PDF extraction dependency missing. Run: pip install -r backend/requirements.txt",
        ) from exc

    try:
        reader = PdfReader(BytesIO(data))
        pages = len(reader.pages)
        extracted = []
        for page in reader.pages[:10]:
            extracted.append(page.extract_text() or "")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Could not read PDF: {exc}") from exc

    text = "\n\n".join(chunk.strip() for chunk in extracted if chunk.strip())
    if not text:
        raise HTTPException(status_code=400, detail="No selectable text found in this PDF")

    return filename, pages, text[:9000]


@app.post("/api/ask")
def ask(body: AskRequest) -> dict[str, Any]:
    try:
        result = run_quorum(body.question.strip(), mode=body.mode)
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
    mode = body.mode

    def worker() -> None:
        try:
            run_quorum(question, mode=mode, on_progress=lambda e: q.put(e))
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
    mode = payload.get("mode") if payload.get("mode") in {"fast", "deep"} else "fast"
    result = run_quorum(question, mode=mode)  # type: ignore[arg-type]
    return {
        "answer": result.answer,
        "consensus": result.consensus.model_dump(),
        "sources": [s.model_dump() for s in result.sources],
        "agents": [a.model_dump() for a in result.agents],
    }


@app.post("/webhook/quorum/agent")
def webhook_quorum_agent(payload: dict[str, Any]) -> dict[str, Any]:
    question = str(payload.get("question") or payload.get("text") or "").strip()
    agent_id = str(payload.get("agent_id") or "").strip().lower()
    if len(question) < 3:
        raise HTTPException(status_code=400, detail="Provide question/text")
    if agent_id not in {"alpha", "bravo", "charlie"}:
        raise HTTPException(status_code=400, detail="agent_id must be alpha, bravo, or charlie")
    mode = payload.get("mode") if payload.get("mode") in {"fast", "deep"} else "fast"
    finding = run_search_agent(agent_id, question, mode=mode)  # type: ignore[arg-type]
    return finding.model_dump()


@app.post("/webhook/quorum/finalize")
def webhook_quorum_finalize(payload: dict[str, Any]) -> dict[str, Any]:
    question = str(payload.get("question") or payload.get("text") or "").strip()
    if len(question) < 3:
        raise HTTPException(status_code=400, detail="Provide question/text")
    mode = payload.get("mode") if payload.get("mode") in {"fast", "deep"} else "fast"
    raw_findings = payload.get("findings") or payload.get("agents") or []
    if not isinstance(raw_findings, list) or not raw_findings:
        raise HTTPException(status_code=400, detail="Provide findings from Alpha, Bravo, and Charlie")
    try:
        findings = [AgentFinding.model_validate(item) for item in raw_findings]
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Invalid agent findings: {exc}") from exc
    consensus = build_consensus(question, findings, mode=mode)  # type: ignore[arg-type]
    answer, sources = write_final_answer(question, findings, consensus, mode=mode)  # type: ignore[arg-type]
    return {
        "answer": answer,
        "consensus": consensus.model_dump(),
        "sources": [s.model_dump() for s in sources],
        "agents": [a.model_dump() for a in findings],
    }
