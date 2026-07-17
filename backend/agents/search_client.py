from __future__ import annotations

import re
import warnings
from html import unescape
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import httpx

DDG_HTML = "https://html.duckduckgo.com/html/"
MAX_PAGE_TEXT = 1800

warnings.filterwarnings(
    "ignore",
    message=r"This package \(`duckduckgo_search`\) has been renamed to `ddgs`.*",
    category=RuntimeWarning,
)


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


def _visible_text(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", html)
    text = _strip_tags(html)
    return text[:MAX_PAGE_TEXT]


def _page_title(html: str) -> str:
    match = re.search(r"(?is)<title[^>]*>(.*?)</title>", html)
    if not match:
        return ""
    return _strip_tags(match.group(1))[:220]


def _arxiv_metadata(html: str) -> tuple[str, str]:
    title = ""
    abstract = ""
    title_match = re.search(
        r'(?is)<h1[^>]*class="[^"]*title[^"]*"[^>]*>(.*?)</h1>',
        html,
    )
    if title_match:
        title = re.sub(r"^\s*Title:\s*", "", _strip_tags(title_match.group(1)), flags=re.I)
    abstract_match = re.search(
        r'(?is)<blockquote[^>]*class="[^"]*abstract[^"]*"[^>]*>(.*?)</blockquote>',
        html,
    )
    if abstract_match:
        abstract = re.sub(
            r"^\s*Abstract:\s*",
            "",
            _strip_tags(abstract_match.group(1)),
            flags=re.I,
        )
    return title[:220], abstract[:1200]


def _parse_results(html: str) -> list[dict[str, str]]:
    """Parse DuckDuckGo HTML SERP without extra dependencies."""
    results: list[dict[str, str]] = []

    link_matches = list(
        re.finditer(
            r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            html,
            flags=re.I | re.S,
        )
    )
    for i, link_match in enumerate(link_matches):
        start = link_match.end()
        end = link_matches[i + 1].start() if i + 1 < len(link_matches) else start + 2500
        block = html[start:end]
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


def _search_with_library(query: str, max_results: int) -> list[dict[str, str]]:
    try:
        from ddgs import DDGS
    except Exception:
        try:
            from duckduckgo_search import DDGS
        except Exception:
            return []

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            rows = list(
                DDGS().text(
                    query,
                    region="us-en",
                    safesearch="moderate",
                    backend="auto",
                    max_results=max_results,
                )
            )
    except Exception:
        return []

    results: list[dict[str, str]] = []
    for row in rows:
        url = str(row.get("href") or row.get("url") or "")
        title = str(row.get("title") or "Untitled")
        snippet = str(row.get("body") or row.get("snippet") or "")
        if url.startswith("http"):
            results.append({"title": title, "url": url, "snippet": snippet[:800]})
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
            parsed = _parse_results(resp.text)
            if parsed:
                return parsed

            resp = client.get(DDG_HTML, params={"q": q})
            resp.raise_for_status()
            return _parse_results(resp.text)

    try:
        raw = _fetch(_domain_query(query, include_domains))
    except Exception:
        raw = []
    if not raw:
        raw = _search_with_library(_domain_query(query, include_domains), max_results)
    if include_domains and len(raw) < 2:
        try:
            raw.extend(_fetch(query))
        except Exception:
            pass
        if len(raw) < 2:
            raw.extend(_search_with_library(query, max_results))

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


def fetch_page_text(url: str) -> str:
    """Fetch a small amount of visible page text for source verification."""
    try:
        with httpx.Client(
            timeout=12.0,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
                )
            },
            trust_env=False,
        ) as client:
            resp = client.get(url)
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "")
            if "text/html" not in content_type and "text/plain" not in content_type:
                return ""
            return _visible_text(resp.text)
    except Exception:
        return ""


def fetch_page_source(url: str) -> dict[str, str]:
    """Fetch a user-provided source URL directly so exact links cannot be lost in search."""
    try:
        with httpx.Client(
            timeout=14.0,
            follow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
                )
            },
            trust_env=False,
        ) as client:
            resp = client.get(url)
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "")
            if "text/html" not in content_type and "text/plain" not in content_type:
                return {
                    "title": url,
                    "url": str(resp.url),
                    "snippet": "User-provided source link. Direct text extraction was not available.",
                    "text": "",
                }
            host = urlparse(str(resp.url)).netloc.lower().removeprefix("www.")
            if host == "arxiv.org":
                arxiv_title, arxiv_abstract = _arxiv_metadata(resp.text)
                if arxiv_title or arxiv_abstract:
                    return {
                        "title": arxiv_title or _page_title(resp.text) or str(resp.url),
                        "url": str(resp.url),
                        "snippet": arxiv_abstract or arxiv_title,
                        "text": " ".join(part for part in [arxiv_title, arxiv_abstract] if part),
                    }
            text = _visible_text(resp.text)
            title = _page_title(resp.text) or str(resp.url)
            return {
                "title": title,
                "url": str(resp.url),
                "snippet": text[:500],
                "text": text,
            }
    except Exception:
        return {
            "title": url,
            "url": url,
            "snippet": "User-provided source link. Direct fetch failed, so Quorum should not treat it as verified text.",
            "text": "",
        }
