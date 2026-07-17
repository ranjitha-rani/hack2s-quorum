#!/usr/bin/env python3
"""CLI smoke test: python -m scripts.smoke_test "What are the latest H1B changes?" """

from __future__ import annotations

import json
import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.pipeline import run_quorum


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["fast", "deep"], default="fast")
    parser.add_argument("question", nargs="*", default=["What are the latest H1B changes?"])
    args = parser.parse_args()

    question = " ".join(args.question) or "What are the latest H1B changes?"
    print(f"Question: {question}")
    print(f"Mode: {args.mode}\n")

    def on_progress(event):
        print(f"[{event.type}] {event.message}")
        if event.type == "agent_done":
            name = event.data.get("agent_name")
            n = len(event.data.get("sources") or [])
            print(f"  → {name}: {n} sources")

    result = run_quorum(question, mode=args.mode, on_progress=on_progress)
    print("\n=== CONSENSUS ===")
    print(json.dumps(result.consensus.model_dump(), indent=2))
    print("\n=== ANSWER ===")
    print(result.answer)


if __name__ == "__main__":
    main()
