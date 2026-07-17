from __future__ import annotations

import json
import os
import time
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError, RateLimitError

load_dotenv()


def get_openai_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key or api_key.startswith("your_"):
        raise RuntimeError(
            "OPENAI_API_KEY is missing. Add it to backend/.env "
            "(or use a RocketRide Cloud-managed model key for the .pipe deploy)."
        )
    base_url = os.getenv("OPENAI_BASE_URL") or None
    timeout = float(os.getenv("OPENAI_TIMEOUT_SECONDS", "30"))
    return OpenAI(api_key=api_key, base_url=base_url, timeout=timeout)


def _max_tokens(default: int) -> int:
    raw = os.getenv("OPENAI_MAX_TOKENS")
    if not raw:
        return default
    try:
        return max(128, int(raw))
    except ValueError:
        return default


def _retry_count() -> int:
    try:
        return max(1, int(os.getenv("OPENAI_RETRIES", "3")))
    except ValueError:
        return 3


def _with_retries(call):
    last_exc: Exception | None = None
    for attempt in range(_retry_count()):
        try:
            return call()
        except (RateLimitError, OpenAIError) as exc:
            last_exc = exc
            if attempt == _retry_count() - 1:
                break
            time.sleep(min(2**attempt, 6))
    assert last_exc is not None
    raise last_exc


def chat_json(
    system: str,
    user: str,
    *,
    temperature: float = 0.2,
    max_tokens: int = 600,
) -> dict[str, Any]:
    client = get_openai_client()
    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    completion = _with_retries(
        lambda: client.chat.completions.create(
            model=model,
            temperature=temperature,
            max_tokens=_max_tokens(max_tokens),
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
    )
    content = completion.choices[0].message.content or "{}"
    return json.loads(content)


def chat_text(
    system: str,
    user: str,
    *,
    temperature: float = 0.3,
    max_tokens: int = 900,
) -> str:
    client = get_openai_client()
    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    completion = _with_retries(
        lambda: client.chat.completions.create(
            model=model,
            temperature=temperature,
            max_tokens=_max_tokens(max_tokens),
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
    )
    return (completion.choices[0].message.content or "").strip()
