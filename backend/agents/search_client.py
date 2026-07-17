from __future__ import annotations

import re
from html import unescape
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import httpx

DDG_HTML = "https://html.duckduckgo.com/html/"


def _domain_query(query: str, include_domains: list[str] | None) -> str:
    if not include_domains:
        return query
    sites = " OR ".join(f"site:{d}" for d in include_domains[:5])
    return f"{query} ({sites})"


def _host(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""


def _matches_domains(url: str, include_domains: list[str] | None) -> bool:
    if not include_domains:
        return True
    host = _host(url)
    if not host:
        return False
    for domain in include_domains:
        d = domain.lower().lstrip(".")
        if host == d or host.endswith("." + d):
            return True
        if d == "edu" and host.endswith(".edu"):
            return True
    return False


def _unwrap_ddg_url(href: str) -> str:
    """DuckDuckGo HTML results often wrap destinations in /l/?uddg=..."""
    if not href:
        return ""
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        qs = parse_qs(parsed.query)
        if "uddg" in qs and qs["uddg"]:
            return unquote(unescape(qs["uddg"][0]))
    return unescape(href)


def _strip_tags(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    return unescape(text.strip())


def _parse_results(html: str) -> list[dict[str, str]]:
    """Parse DuckDuckGo HTML SERP without extra dependencies."""
    results: list[dict[str, str]] = []

    # Each result block typically contains result__a and result__snippet
    blocks = re.split(r'<div[^>]*class="[^"]*result[^"]*"', html)
    for block in blocks[1:]:
        link_match = re.search(
            r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            block,
            flags=re.I | re.S,
        )
        if not link_match:
            continue
        url = _unwrap_ddg_url(link_match.group(1))
        title = _strip_tags(link_match.group(2))
        snip_match = re.search(
            r'<(?:a|td|div)[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)(?:</(?:a|td|div)>)',
            block,
            flags=re.I | re.S,
        )
        snippet = _strip_tags(snip_match.group(1)) if snip_match else ""
        if not url or not url.startswith("http"):
            continue
        if "duckduckgo.com" in urlparse(url).netloc:
            continue
        results.append({"title": title or "Untitled", "url": url, "snippet": snippet[:800]})
    return results


def search_web(
    query: str,
    *,
    include_domains: list[str] | None = None,
    depth: str = "standard",
    max_results: int = 6,
) -> list[dict[str, Any]]:
    """Search the live web via DuckDuckGo HTML and normalize to {title, url, snippet}."""
    del depth  # call-site compatibility

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        )
    }

    def _fetch(q: str) -> list[dict[str, str]]:
        # trust_env=False avoids broken sandbox/corporate HTTP proxies
        with httpx.Client(
            timeout=30.0,
            follow_redirects=True,
            headers=headers,
            trust_env=False,
        ) as client:
            resp = client.post(DDG_HTML, data={"q": q, "b": ""})
            resp.raise_for_status()
            return _parse_results(resp.text)

    raw = _fetch(_domain_query(query, include_domains))
    if include_domains and len(raw) < 2:
        raw.extend(_fetch(query))

    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()

    # Prefer domain matches first
    ordered = raw
    if include_domains:
        preferred = [r for r in raw if _matches_domains(r["url"], include_domains)]
        others = [r for r in raw if r not in preferred]
        ordered = preferred + others

    for item in ordered:
        url = item["url"]
        if url in seen:
            continue
        seen.add(url)
        normalized.append(
            {
                "title": item["title"],
                "url": url,
                "snippet": item.get("snippet", "")[:800],
            }
        )
        if len(normalized) >= max_results:
            break

    return normalized
