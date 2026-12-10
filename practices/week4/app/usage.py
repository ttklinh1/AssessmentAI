"""Track embedding usage in JSONL and enforce a configurable cumulative budget."""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

from app.config import settings

_LOCK = Lock()


class BudgetExceededError(RuntimeError):
    """Raised before an API call when its estimated cost exceeds the budget."""


def calculate_embedding_cost(total_tokens: int, price_per_1m_tokens: float | None = None) -> float:
    """Return estimated USD cost for standard (non-Batch) embedding usage."""
    if total_tokens < 0:
        raise ValueError('total_tokens cannot be negative')
    rate = settings.embedding_price_per_1m_tokens if price_per_1m_tokens is None else price_per_1m_tokens
    if rate < 0:
        raise ValueError('price_per_1m_tokens cannot be negative')
    return total_tokens / 1_000_000 * rate


class UsageTracker:
    def __init__(self, path: Path | None = None, max_budget_usd: float | None = None):
        self.path = Path(path) if path is not None else settings.usage_log_path
        self.max_budget_usd = settings.max_usage_usd if max_budget_usd is None else float(max_budget_usd)
        if self.max_budget_usd <= 0:
            raise ValueError('max_budget_usd must be greater than 0')

    @staticmethod
    def estimate_tokens(texts: list[str]) -> int:
        """Conservative preflight estimate; actual usage comes from the API response."""
        # Deliberately approximate only. It is not the official OpenAI tokenizer.
        return max(1, math.ceil(sum(len(text) for text in texts) / 3))

    def load_usage_events(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        events: list[dict[str, Any]] = []
        with self.path.open(encoding='utf-8') as file:
            for line_number, line in enumerate(file, start=1):
                if line.strip():
                    try:
                        events.append(json.loads(line))
                    except json.JSONDecodeError as exc:
                        raise ValueError(f'Invalid usage log at line {line_number}: {exc}') from exc
        return events

    def get_total_usage(self) -> float:
        return sum(
            float(event.get('estimated_cost_usd', 0.0))
            for event in self.load_usage_events()
            if event.get('status', 'success') == 'success'
        )

    def check_budget(self, estimated_tokens: int) -> None:
        """Reject a request before sending it if projected usage exceeds the cap."""
        if estimated_tokens < 0:
            raise ValueError('estimated_tokens cannot be negative')
        estimated_cost = calculate_embedding_cost(estimated_tokens)
        with _LOCK:
            current = self.get_total_usage()
            projected = current + estimated_cost
            if projected > self.max_budget_usd:
                raise BudgetExceededError(
                    'Embedding request blocked by cost limit: '
                    f'current=${current:.8f}, estimated=${estimated_cost:.8f}, '
                    f'limit=${self.max_budget_usd:.2f}'
                )

    def record_embedding(
        self, *, operation: str, model: str, input_count: int,
        prompt_tokens: int, total_tokens: int, request_id: str | None = None,
    ) -> dict[str, Any]:
        cost = calculate_embedding_cost(total_tokens)
        event = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'provider': 'openai',
            'endpoint': 'embeddings',
            'operation': operation,
            'model': model,
            'api_requests': 1,
            'input_count': input_count,
            'prompt_tokens': prompt_tokens,
            'total_tokens': total_tokens,
            'estimated_cost_usd': round(cost, 12),
            'request_id': request_id,
            'status': 'success',
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _LOCK:
            with self.path.open('a', encoding='utf-8') as file:
                file.write(json.dumps(event, ensure_ascii=False) + '\n')
        return event

    def get_usage_summary(self) -> dict[str, float]:
        total = self.get_total_usage()
        return {
            'total_usage_usd': round(total, 12),
            'max_budget_usd': self.max_budget_usd,
            'remaining_budget_usd': round(max(0.0, self.max_budget_usd - total), 12),
            'usage_percentage': round(total / self.max_budget_usd * 100, 4),
        }


def load_usage_events(path: Path | None = None) -> list[dict[str, Any]]:
    return UsageTracker(path=path).load_usage_events()
