import json

from app.observability import Observability
from app.security import redact


def test_event_log_redacts_secret(tmp_path):
    path = tmp_path / "events.jsonl"
    obs = Observability(str(path))
    obs.emit("test", api_key="secret-value", latency_ms=12)
    row = json.loads(path.read_text(encoding="utf-8"))
    assert row["api_key"] == "[REDACTED]"
    assert row["latency_ms"] == 12


def test_redaction_does_not_change_safe_numbers():
    assert redact({"tokens": 123, "cost": 0.01}) == {"tokens": 123, "cost": 0.01}


def test_token_cost_and_tool_trace_are_recorded_and_redacted(tmp_path):
    path = tmp_path / "events.jsonl"
    obs = Observability(str(path))
    obs.record_llm_usage(
        model="gpt-4o-mini", prompt_tokens=1000, completion_tokens=500,
        input_cost_per_1k=0.00015, output_cost_per_1k=0.0006,
        trace_id="trace-123",
    )
    obs.record_tool_call(
        tool_name="jira", action="issue.read", outcome="success",
        latency_ms=42.5, trace_id="trace-123",
    )
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    usage = next(row for row in rows if row["event"] == "llm_usage")
    trace = next(row for row in rows if row["event"] == "tool_trace")
    assert usage["total_tokens"] == 1500
    assert usage["estimated_cost_usd"] == 0.00045
    assert trace["tool_name"] == "jira"
    assert trace["latency_ms"] == 42.5


def test_week6_tool_trace_redacts_secret_and_records_latency(tmp_path):
    from app.trace_logger import TraceLogger
    path = tmp_path / "tool-trace.jsonl"
    trace = TraceLogger(path)
    row = trace.record_tool_call(
        "jira", {"project_key": "ALPHA", "api_key": "sk-test"},
        status_code=200, result={"issue_key": "ALPHA-1"}, latency_ms=18.4,
    )
    assert row["parameters"]["api_key"] == "[REDACTED]"
    assert row["latency_ms"] == 18.4
    assert "sk-test" not in path.read_text(encoding="utf-8")
