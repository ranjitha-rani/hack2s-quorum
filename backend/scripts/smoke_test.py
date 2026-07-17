#!/usr/bin/env python3
"""CLI smoke test: python -m scripts.smoke_test "What are the latest H1B changes?" """

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.pipeline import run_quorum


def main() -> None:
    question = " ".join(sys.argv[1:]) or "What are the latest H1B changes?"
    print(f"Question: {question}\n")

    def on_progress(event):
        print(f"[{event.type}] {event.message}")
        if event.type == "agent_done":
            name = event.data.get("agent_name")
            n = len(event.data.get("sources") or [])
            print(f"  → {name}: {n} sources")

    result = run_quorum(question, on_progress=on_progress)
    print("\n=== CONSENSUS ===")
    print(json.dumps(result.consensus.model_dump(), indent=2))
    print("\n=== ANSWER ===")
    print(result.answer)


if __name__ == "__main__":
    main()
