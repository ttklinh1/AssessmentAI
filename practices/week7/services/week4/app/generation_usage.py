"""Cost-aware JSONL audit log for GPT generation attempts.

Pricing is configurable and defaults to the supplied GPT-4o-mini rates:
$0.15 / 1M uncached input tokens, $0.075 / 1M cached input tokens,
$0.60 / 1M output tokens.
"""
from __future__ import annotations
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

from app.config import settings

_LOCK = Lock()


class GenerationBudgetExceededError(RuntimeError):
    """Raised before generation when the estimated request exceeds its budget."""


def calculate_generation_cost(
    input_tokens: int,
    output_tokens: int,
    cached_input_tokens: int = 0,
    *,
    input_price_per_1m: float | None = None,
    output_price_per_1m: float | None = None,
    cached_input_price_per_1m: float | None = None,
) -> float:
    """Calculate USD cost, separating cached input from uncached input."""
    if min(input_tokens, output_tokens, cached_input_tokens) < 0:
        raise ValueError("Token counts cannot be negative")
    if cached_input_tokens > input_tokens:
        raise ValueError("cached_input_tokens cannot exceed input_tokens")

    input_rate = settings.generation_input_price_per_1m_tokens if input_price_per_1m is None else input_price_per_1m
    output_rate = settings.generation_output_price_per_1m_tokens if output_price_per_1m is None else output_price_per_1m
    cached_rate = settings.generation_cached_input_price_per_1m_tokens if cached_input_price_per_1m is None else cached_input_price_per_1m
    if min(input_rate, output_rate, cached_rate) < 0:
        raise ValueError("Prices cannot be negative")

    uncached_input_tokens = input_tokens - cached_input_tokens
    return (
        uncached_input_tokens * input_rate
        + cached_input_tokens * cached_rate
        + output_tokens * output_rate
    ) / 1_000_000


class GenerationUsageTracker:
    def __init__(self, path: Path | None = None, max_budget_usd: float | None = None):
        self.path = Path(path) if path is not None else settings.generation_usage_log_path
        self.max_budget_usd = settings.generation_max_usage_usd if max_budget_usd is None else float(max_budget_usd)
        if self.max_budget_usd <= 0:
            raise ValueError("max_budget_usd must be greater than 0")

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Conservative character-based estimate, not an official tokenizer."""
        return max(1, math.ceil(len(text) / 3))

    def load(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        with self.path.open(encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def get_total_usage(self) -> float:
        # Only actual costs returned/derived from provider usage are included.
        return sum(
            float(event.get("actual_cost_usd") or 0.0)
            for event in self.load()
            if event.get("status") == "success"
        )

    def check_budget(self, estimated_input_tokens: int, expected_output_tokens: int) -> float:
        estimate = calculate_generation_cost(estimated_input_tokens, expected_output_tokens)
        with _LOCK:
            current = self.get_total_usage()
            projected = current + estimate
            if projected > self.max_budget_usd:
                raise GenerationBudgetExceededError(
                    "Generation request blocked by cost limit: "
                    f"current=${current:.8f}, estimated=${estimate:.8f}, "
                    f"limit=${self.max_budget_usd:.2f}"
                )
        return estimate

    def record(
        self, *, model: str, status: str, input_tokens: int | None = None,
        output_tokens: int | None = None, cached_input_tokens: int | None = None,
        estimated_cost_usd: float | None = None, request_id: str | None = None,
        error_type: str | None = None, error_message: str | None = None,
    ) -> dict[str, Any]:
        actual_cost = None
        if input_tokens is not None and output_tokens is not None:
            cached = cached_input_tokens or 0
            actual_cost = calculate_generation_cost(input_tokens, output_tokens, cached)
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "provider": "openai",
            "endpoint": "chat.completions",
            "operation": "rag_answer",
            "model": model,
            "status": status,
            "input_tokens": input_tokens,
            "cached_input_tokens": cached_input_tokens,
            "uncached_input_tokens": (input_tokens - (cached_input_tokens or 0)) if input_tokens is not None else None,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens if input_tokens is not None and output_tokens is not None else None,
            "estimated_cost_usd": round(estimated_cost_usd, 12) if estimated_cost_usd is not None else None,
            "actual_cost_usd": round(actual_cost, 12) if actual_cost is not None else None,
            "cost_status": "measured" if actual_cost is not None else "unknown",
            "pricing_usd_per_1m": {
                "input": settings.generation_input_price_per_1m_tokens,
                "cached_input": settings.generation_cached_input_price_per_1m_tokens,
                "output": settings.generation_output_price_per_1m_tokens,
            },
            "request_id": request_id,
            "error_type": error_type,
            # Never log prompts, retrieved evidence, or API keys.
            "error_message": error_message[:300] if error_message else None,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _LOCK, self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    def get_summary(self) -> dict[str, float]:
        events = self.load()
        total = self.get_total_usage()
        return {
            "total_generation_cost_usd": round(total, 12),
            "max_generation_budget_usd": self.max_budget_usd,
            "remaining_generation_budget_usd": round(max(0.0, self.max_budget_usd - total), 12),
            "successful_requests": float(sum(e.get("status") == "success" for e in events)),
            "failed_requests": float(sum(e.get("status") == "failed" for e in events)),
            "requests_with_unknown_cost": float(sum(e.get("cost_status") == "unknown" for e in events)),
        }
