
import json

from app.usage_report import (
    build_usage_report,
    generate_usage_report,
)


def test_build_usage_report():
    records = [
        {
            "model": "gpt-4o-mini",
            "request_id": "req_001",
            "input_tokens": 1000,
            "cached_input_tokens": 200,
            "output_tokens": 300,
            "total_tokens": 1300,
            "estimated_cost_usd": 0.00024,
            "status": "success",
            "error_type": None,
        },
        {
            "model": "gpt-4o-mini",
            "request_id": None,
            "input_tokens": None,
            "cached_input_tokens": None,
            "output_tokens": None,
            "total_tokens": None,
            "estimated_cost_usd": None,
            "status": "failed",
            "error_type": "APITimeoutError",
        },
    ]

    report = build_usage_report(records)

    summary = report["summary"]

    assert summary["total_requests"] == 2
    assert summary["successful_requests"] == 1
    assert summary["failed_requests"] == 1
    assert summary["success_rate"] == 50.0
    assert summary["estimated_cost_usd"] == 0.00024
    assert summary["cost_records_unknown"] == 1

    assert report["token_usage"]["input_tokens"]["total"] == 1000
    assert report["token_usage"]["input_tokens"]["unknown_records"] == 1

    assert report["errors"]["APITimeoutError"] == 1


def test_generate_usage_report(tmp_path):
    log_path = tmp_path / "generation_usage.jsonl"

    record = {
        "model": "gpt-4o-mini",
        "request_id": "req_001",
        "input_tokens": 100,
        "cached_input_tokens": 0,
        "output_tokens": 50,
        "total_tokens": 150,
        "estimated_cost_usd": 0.0001,
        "status": "success",
        "error_type": None,
    }

    log_path.write_text(
        json.dumps(record) + "\n",
        encoding="utf-8",
    )

    json_path = tmp_path / "report.json"
    md_path = tmp_path / "report.md"

    report = generate_usage_report(
        log_path=log_path,
        json_report_path=json_path,
        markdown_report_path=md_path,
    )

    assert report["summary"]["total_requests"] == 1
    assert json_path.exists()
    assert md_path.exists()

    saved_report = json.loads(
        json_path.read_text(encoding="utf-8")
    )

    assert saved_report["summary"]["successful_requests"] == 1


def test_malformed_jsonl_is_counted(tmp_path):
    log_path = tmp_path / "generation_usage.jsonl"

    log_path.write_text(
        '{"status":"success"}\n'
        'invalid-json\n',
        encoding="utf-8",
    )

    report = generate_usage_report(
        log_path=log_path,
        json_report_path=tmp_path / "report.json",
        markdown_report_path=tmp_path / "report.md",
    )

    assert report["summary"]["total_requests"] == 1
    assert report["summary"]["malformed_lines"] == 1


def test_empty_log_generates_empty_report(tmp_path):
    report = generate_usage_report(
        log_path=tmp_path / "missing.jsonl",
        json_report_path=tmp_path / "report.json",
        markdown_report_path=tmp_path / "report.md",
    )

    assert report["summary"]["total_requests"] == 0
    assert report["summary"]["estimated_cost_usd"] == 0
