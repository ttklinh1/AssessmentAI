import json
from types import SimpleNamespace
from app.usage import UsageTracker

def test_success_usage_and_cached_cost(tmp_path):
    tracker = UsageTracker(tmp_path / "usage.jsonl")
    response = SimpleNamespace(
        id="resp_abc",
        usage=SimpleNamespace(
            input_tokens=1000, output_tokens=500, total_tokens=1500,
            input_tokens_details=SimpleNamespace(cached_tokens=200)
        )
    )
    row = tracker.record_success(response)
    expected = (800 * .15 + 200 * .075 + 500 * .60) / 1_000_000
    assert abs(row["estimated_cost_usd"] - expected) < 1e-12
    assert row["request_id"] == "resp_abc"
    assert row["cached_input_tokens"] == 200

def test_failed_request_has_unknown_cost(tmp_path):
    path = tmp_path / "usage.jsonl"
    UsageTracker(path).record_failure(RuntimeError("network timeout"))
    row = json.loads(path.read_text(encoding="utf-8").strip())
    assert row["status"] == "failed"
    assert row["estimated_cost_usd"] is None
    assert row["input_tokens"] is None

def test_budget_hard_stop(tmp_path, monkeypatch):
    import app.usage as usage_module
    monkeypatch.setattr(usage_module, "MAX_BUDGET_USD", 0.000001)
    tracker = UsageTracker(tmp_path / "usage.jsonl")
    tracker.record_success(SimpleNamespace(usage=SimpleNamespace(
        input_tokens=10000, output_tokens=10000,
        input_tokens_details=SimpleNamespace(cached_tokens=0)
    )))
    from app.usage import BudgetExceededError
    import pytest
    with pytest.raises(BudgetExceededError):
        tracker.ensure_budget_available()
