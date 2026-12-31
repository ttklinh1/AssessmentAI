"""OpenAI API usage/cost ledger. One JSON object is appended per model response/failure."""
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from app.security import redact
from app.config import (
    USAGE_LOG_PATH, OPENAI_MODEL, MAX_BUDGET_USD,
    INPUT_PRICE_PER_1M, CACHED_INPUT_PRICE_PER_1M, OUTPUT_PRICE_PER_1M,
)

_lock = threading.Lock()

def _value(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)

class BudgetExceededError(RuntimeError):
    pass

class UsageTracker:
    def __init__(self, path=USAGE_LOG_PATH, model=OPENAI_MODEL):
        self.path = Path(path)
        self.model = model

    def cumulative_known_cost(self):
        total = 0.0
        if not self.path.exists():
            return total
        with self.path.open("r", encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    if row.get("status") == "success" and row.get("estimated_cost_usd") is not None:
                        total += float(row["estimated_cost_usd"])
                except (json.JSONDecodeError, TypeError, ValueError):
                    continue
        return total

    def budget_status(self, total=None):
        total = self.cumulative_known_cost() if total is None else total
        if total >= MAX_BUDGET_USD:
            return "MAX_BUDGET_REACHED"
        return "OK"

    def ensure_budget_available(self):
        total = self.cumulative_known_cost()
        if total >= MAX_BUDGET_USD:
            raise BudgetExceededError(
                f"Known generation cost is ${total:.6f}; maximum budget is ${MAX_BUDGET_USD:.2f}. "
                "New model calls are blocked."
            )
        return {"cumulative_known_cost_usd": round(total, 10),
                "budget_status": self.budget_status(total)}

    def _append(self, row):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _lock, self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def record_success(self, response, operation="agent_run"):
        usage = _value(response, "usage")
        if usage is None:
            token_fields = {
                "input_tokens": None, "cached_input_tokens": None,
                "uncached_input_tokens": None, "output_tokens": None,
                "total_tokens": None, "estimated_cost_usd": None,
            }
        else:
            input_tokens = _value(usage, "input_tokens", _value(usage, "prompt_tokens"))
            output_tokens = _value(usage, "output_tokens", _value(usage, "completion_tokens"))
            total_tokens = _value(usage, "total_tokens")
            details = _value(usage, "input_tokens_details",
                             _value(usage, "prompt_tokens_details", {}))
            cached = int(_value(details, "cached_tokens", 0) or 0)
            if input_tokens is None or output_tokens is None:
                uncached, cost = None, None
            else:
                uncached = max(int(input_tokens) - cached, 0)
                cost = (
                    uncached * INPUT_PRICE_PER_1M
                    + cached * CACHED_INPUT_PRICE_PER_1M
                    + int(output_tokens) * OUTPUT_PRICE_PER_1M
                ) / 1_000_000
            token_fields = {
                "input_tokens": input_tokens,
                "cached_input_tokens": cached,
                "uncached_input_tokens": uncached,
                "output_tokens": output_tokens,
                "total_tokens": total_tokens if total_tokens is not None else (
                    int(input_tokens) + int(output_tokens)
                    if input_tokens is not None and output_tokens is not None else None
                ),
                "estimated_cost_usd": round(cost, 10) if cost is not None else None,
            }

        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": operation,
            "model": self.model,
            "request_id": _value(response, "_request_id",
                                 _value(response, "request_id", _value(response, "id"))),
            "status": "success",
            **token_fields,
            "error_type": None,
            "error_message": None,
        }
        self._append(row)
        total = self.cumulative_known_cost()
        row["cumulative_known_cost_usd"] = round(total, 10)
        row["budget_status"] = self.budget_status(total)
        return row

    def record_failure(self, error, operation="agent_run"):
        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "operation": operation,
            "model": self.model,
            "request_id": getattr(error, "request_id", None),
            "status": "failed",
            "input_tokens": None,
            "cached_input_tokens": None,
            "uncached_input_tokens": None,
            "output_tokens": None,
            "total_tokens": None,
            "estimated_cost_usd": None,
            "error_type": type(error).__name__,
            "error_message": redact(str(error))[:500],
        }
        self._append(row)
        total = self.cumulative_known_cost()
        row["cumulative_known_cost_usd"] = round(total, 10)
        row["budget_status"] = self.budget_status(total)
        return row
