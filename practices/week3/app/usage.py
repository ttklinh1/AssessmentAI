"""Track successful OpenAI embedding usage without storing prompts or API keys."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

from app.config import settings

_LOCK = Lock()


def calculate_embedding_cost(prompt_tokens: int, price_per_1m_tokens: float | None = None) -> float:
    """Return estimated USD cost for standard (non-Batch) embedding usage."""
    if prompt_tokens < 0:
        raise ValueError("prompt_tokens cannot be negative")
    rate = settings.embedding_price_per_1m_tokens if price_per_1m_tokens is None else price_per_1m_tokens
    if rate < 0:
        raise ValueError("price_per_1m_tokens cannot be negative")
    return prompt_tokens / 1_000_000 * rate


class UsageTracker:
    def __init__(self, path: Path | None = None):
        self.path = path or settings.usage_log_path

    def record_embedding(
        self, *, operation: str, model: str, input_count: int,
        prompt_tokens: int, request_id: str | None = None,
    ) -> dict[str, Any]:
        cost = calculate_embedding_cost(prompt_tokens)
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "provider": "openai",
            "endpoint": "embeddings",
            "operation": operation,
            "model": model,
            "api_requests": 1,
            "input_count": input_count,
            "prompt_tokens": prompt_tokens,
            "estimated_cost_usd": round(cost, 12),
            "request_id": request_id,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _LOCK:
            with self.path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event


def load_usage_events(path: Path | None = None) -> list[dict[str, Any]]:
    source = path or settings.usage_log_path
    if not source.exists():
        return []
    events = []
    with source.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if line.strip():
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid usage log at line {line_number}: {exc}") from exc
    return events
