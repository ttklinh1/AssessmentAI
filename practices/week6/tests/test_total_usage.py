import json

from app.total_usage import TotalUsageManager, generate_total_usage_report


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_aggregates_week3_week4_week5_with_different_schemas(tmp_path):
    w3 = tmp_path / "w3.jsonl"
    w4 = tmp_path / "w4.jsonl"
    w5 = tmp_path / "w5.jsonl"
    write_jsonl(w3, [{
        "timestamp": "2026-12-01T00:00:00Z", "provider": "openai",
        "endpoint": "embeddings", "operation": "ingest",
        "model": "text-embedding-3-small", "prompt_tokens": 1000,
        "total_tokens": 1000, "estimated_cost_usd": 0.00002,
        "request_id": "req_w3", "status": "success",
    }])
    write_jsonl(w4, [{
        "model": "gpt-4o-mini", "input_tokens": 2000,
        "cached_input_tokens": 500, "output_tokens": 300,
        "total_tokens": 2300, "actual_cost_usd": 0.0003,
        "estimated_cost_usd": 0.00031, "request_id": "req_w4",
        "status": "success", "operation": "rag_answer",
    }])
    write_jsonl(w5, [{
        "model": "gpt-4o-mini", "input_tokens": 400,
        "cached_input_tokens": 0, "output_tokens": 100,
        "total_tokens": 500, "estimated_cost_usd": 0.00012,
        "request_id": "req_w5", "status": "success", "operation": "agent_run",
    }])

    report = TotalUsageManager({
        "week3": {"embedding": w3},
        "week4": {"generation": w4},
        "week5": {"generation": w5},
    }).build_report()

    assert report["summary"]["total_api_requests"] == 3
    assert report["summary"]["known_cost_usd"] == 0.00044
    assert report["by_week"]["week3"]["input_tokens"]["total"] == 1000
    assert report["by_week"]["week4"]["known_cost_usd"] == 0.0003
    assert report["by_week"]["week5"]["output_tokens"]["total"] == 100


def test_failed_request_keeps_unknown_tokens_and_cost(tmp_path):
    log = tmp_path / "failed.jsonl"
    write_jsonl(log, [{
        "model": "gpt-4o-mini", "status": "failed", "input_tokens": None,
        "output_tokens": None, "total_tokens": None,
        "estimated_cost_usd": None, "error_type": "APITimeoutError",
    }])
    report = TotalUsageManager({"week5": {"generation": log}}).build_report()
    assert report["summary"]["failed_requests"] == 1
    assert report["summary"]["known_cost_usd"] == 0
    assert report["summary"]["unknown_cost_records"] == 1
    assert report["by_week"]["week5"]["input_tokens"]["unknown_records"] == 1
    assert report["errors"]["APITimeoutError"] == 1


def test_duplicate_source_path_is_not_counted_twice(tmp_path):
    log = tmp_path / "same.jsonl"
    write_jsonl(log, [{"request_id": "req_same", "status": "success", "estimated_cost_usd": 0.1}])
    report = TotalUsageManager({
        "week3": {"embedding": log},
        "week4": {"generation": log},
    }).build_report()
    assert report["summary"]["total_log_records"] == 1


def test_duplicate_request_id_is_counted_once_across_different_files(tmp_path):
    first, second = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    row = {"request_id": "req_repeat", "status": "success", "estimated_cost_usd": 0.2}
    write_jsonl(first, [row])
    write_jsonl(second, [row])
    report = TotalUsageManager({
        "week4": {"generation": first},
        "week5": {"generation": second},
    }).build_report()
    assert report["summary"]["total_log_records"] == 1
    assert report["summary"]["known_cost_usd"] == 0.2


def test_malformed_lines_and_missing_file_are_safe(tmp_path):
    log = tmp_path / "broken.jsonl"
    log.write_text('{"status":"success","estimated_cost_usd":0.01}\nnot-json\n', encoding="utf-8")
    report = TotalUsageManager({
        "week3": {"embedding": log},
        "week4": {"generation": tmp_path / "not-created.jsonl"},
    }).build_report()
    assert report["summary"]["malformed_lines"] == 1
    assert report["summary"]["known_cost_usd"] == 0.01


def test_report_files_are_generated(tmp_path):
    source = tmp_path / "w5.jsonl"
    write_jsonl(source, [{"status": "success", "estimated_cost_usd": 0.01, "model": "gpt-4o-mini"}])
    json_out, md_out = tmp_path / "out/report.json", tmp_path / "out/report.md"
    report = generate_total_usage_report(
        manager=TotalUsageManager({"week5": {"generation": source}}),
        json_path=json_out,
        markdown_path=md_out,
    )
    assert report["summary"]["known_cost_usd"] == 0.01
    assert json_out.exists() and md_out.exists()
    assert "Weeks 3–5" in md_out.read_text(encoding="utf-8")
