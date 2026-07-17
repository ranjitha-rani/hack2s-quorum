from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


RunMode = Literal["fast", "deep"]


class Source(BaseModel):
    title: str
    url: str
    snippet: str = ""
    text: str = ""


class AgentFinding(BaseModel):
    agent_id: Literal["alpha", "bravo", "charlie"]
    agent_name: str
    role: str
    status: Literal["pending", "searching", "done", "error"] = "pending"
    summary: str = ""
    sources: list[Source] = Field(default_factory=list)
    key_facts: list[str] = Field(default_factory=list)
    error: str | None = None


class ConsensusResult(BaseModel):
    agree: bool
    agreement_ratio: str  # e.g. "3/3"
    confidence: float
    overlapping_facts: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    rationale: str = ""


class QuorumAnswer(BaseModel):
    question: str
    mode: RunMode = "fast"
    agents: list[AgentFinding]
    consensus: ConsensusResult
    answer: str
    sources: list[Source]
    raw: dict[str, Any] = Field(default_factory=dict)


class ProgressEvent(BaseModel):
    type: Literal[
        "status",
        "agent_start",
        "agent_done",
        "agent_error",
        "consensus",
        "answer",
        "done",
        "error",
    ]
    message: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
