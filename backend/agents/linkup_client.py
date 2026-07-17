from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from linkup import LinkupClient

load_dotenv()


def get_linkup_client() -> LinkupClient:
    api_key = os.getenv("LINKUP_API_KEY")
    if not api_key or api_key.startswith("your_"):
        raise RuntimeError(
            "LINKUP_API_KEY is missing. Get one at https://app.linkup.so and put it in backend/.env"
        )
    return LinkupClient(api_key=api_key)


def search_web(
    query: str,
    *,
    include_domains: list[str] | None = None,
    depth: str = "standard",
    max_results: int = 6,
) -> list[dict[str, Any]]:
    """Call Linkup Search and normalize to {title, url, snippet}."""
    client = get_linkup_client()

    kwargs: dict[str, Any] = {
        "query": query,
        "depth": depth,
        "output_type": "searchResults",
    }
    if include_domains:
        kwargs["include_domains"] = include_domains
    if max_results:
        kwargs["max_results"] = max_results

    response = client.search(**kwargs)

    # SDK may return object or dict depending on version
    results = getattr(response, "results", None)
    if results is None and isinstance(response, dict):
        results = response.get("results") or response.get("searchResults") or []
    if results is None:
        # sourcedAnswer-like fallback
        sources = getattr(response, "sources", None)
        if sources is None and isinstance(response, dict):
            sources = response.get("sources", [])
        results = sources or []

    normalized: list[dict[str, Any]] = []
    for item in results:
        if hasattr(item, "model_dump"):
            item = item.model_dump()
        elif not isinstance(item, dict):
            item = {
                "type": getattr(item, "type", "text"),
                "name": getattr(item, "name", None) or getattr(item, "title", ""),
                "url": getattr(item, "url", ""),
                "content": getattr(item, "content", None)
                or getattr(item, "snippet", ""),
            }
        # Skip image-only hits for citation grounding
        if item.get("type") == "image":
            continue
        title = item.get("name") or item.get("title") or "Untitled"
        url = item.get("url") or ""
        snippet = item.get("content") or item.get("snippet") or ""
        if not url:
            continue
        normalized.append({"title": title, "url": url, "snippet": snippet[:800]})

    return normalized
