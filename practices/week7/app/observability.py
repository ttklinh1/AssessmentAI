"""Phase 4: structured, redacted JSONL observability."""
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from app.security import redact

logger = logging.getLogger("assessmentai")


class Observability:
    def __init__(self, path: str = "logs/events.jsonl"):
        self.path = Path(path)

    def emit(self, event: str, **fields) -> None:
        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_id": str(uuid.uuid4()),
            "event": event,
            **redact(fields),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    def record_llm_usage(
        self, *, model: str, prompt_tokens: int, completion_tokens: int,
        input_cost_per_1k: float, output_cost_per_1k: float, trace_id: str,
    ) -> None:
        if min(prompt_tokens, completion_tokens) < 0:
            raise ValueError("Token counts must be non-negative")
        if min(input_cost_per_1k, output_cost_per_1k) < 0:
            raise ValueError("Token prices must be non-negative")
        cost = (prompt_tokens / 1000 * input_cost_per_1k
                + completion_tokens / 1000 * output_cost_per_1k)
        self.emit(
            "llm_usage", model=model, prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            estimated_cost_usd=round(cost, 8), trace_id=trace_id,
        )

    def record_tool_call(
        self, *, tool_name: str, action: str, outcome: str,
        latency_ms: float, trace_id: str,
    ) -> None:
        self.emit(
            "tool_trace", tool_name=tool_name, action=action,
            outcome=outcome, latency_ms=round(latency_ms, 2),
            trace_id=trace_id,
        )

    def timed(self, event: str):
        return _Timer(self, event)


class _Timer:
    def __init__(self, obs, event):
        self.obs, self.event = obs, event
        self.started = None

    def __enter__(self):
        self.started = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc, tb):
        elapsed_ms = round((time.perf_counter() - self.started) * 1000, 2)
        self.obs.emit(self.event, latency_ms=elapsed_ms,
                      outcome="error" if exc else "success",
                      error_type=type(exc).__name__ if exc else None)
