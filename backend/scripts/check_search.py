#!/usr/bin/env python3
"""Check whether live DuckDuckGo search is reachable from this machine."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.search_agents import AGENT_SPECS, run_search_agent


def main() -> None:
    query = " ".join(sys.argv[1:]) or "What are the latest H1B changes?"
    print(f"Checking Quorum's DuckDuckGo agent searches for: {query}")
    total = 0
    for agent_id in AGENT_SPECS:
        finding = run_search_agent(agent_id, query, mode="fast")
        count = len(finding.sources)
        total += count
        label = f"{finding.agent_name} ({finding.role})"
        if finding.status == "done":
            print(f"OK: {label}: {count} sources")
            for source in finding.sources[:2]:
                print(f"  - {source.title} — {source.url}")
        else:
            print(f"FAILED: {label}: {finding.error}")

    if total == 0:
        print("\nFAILED: all DuckDuckGo-backed agents returned zero usable results.")
        print("Try a different network/hotspot or wait for the DuckDuckGo challenge to cool down.")
        raise SystemExit(1)

    print(f"\nOK: {total} total sources across agents.")


if __name__ == "__main__":
    main()
