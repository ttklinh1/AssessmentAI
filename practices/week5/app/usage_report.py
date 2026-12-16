
"""Generate JSON and Markdown reports from generation usage JSONL logs."""

import json
from collections import Counter, defaultdict
from pathlib import Path


DEFAULT_LOG_PATH = Path("evidence/generation_usage.jsonl")
DEFAULT_JSON_REPORT = Path("evidence/generation_usage_report.json")
DEFAULT_MD_REPORT = Path("evidence/generation_usage_report.md")


def load_usage_records(log_path=DEFAULT_LOG_PATH):
    """Load valid JSONL records and count malformed lines."""
    path = Path(log_path)

    if not path.exists():
        return [], 0

    records = []
    malformed_lines = 0

    with path.open("r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue

            try:
                record = json.loads(line)
                if isinstance(record, dict):
                    records.append(record)
                else:
                    malformed_lines += 1
            except json.JSONDecodeError:
                malformed_lines += 1

    return records, malformed_lines


def _safe_number(value):
    """Return a non-negative number or None."""
    if isinstance(value, bool):
        return None

    if isinstance(value, (int, float)) and value >= 0:
        return value

    return None


def _sum_known(records, field):
    """Sum known values without treating missing values as zero usage."""
    values = [
        _safe_number(record.get(field))
        for record in records
    ]
    known_values = [value for value in values if value is not None]

    return {
        "total": sum(known_values),
        "known_records": len(known_values),
        "unknown_records": len(values) - len(known_values),
    }


def build_usage_report(records, malformed_lines=0):
    """Aggregate generation usage records into a report."""
    total_requests = len(records)

    successful = [
        row for row in records
        if str(row.get("status", "")).lower() in {"success", "succeeded"}
    ]

    failed = [
        row for row in records
        if str(row.get("status", "")).lower() in {"failed", "error"}
    ]

    other = total_requests - len(successful) - len(failed)

    token_fields = [
        "input_tokens",
        "cached_input_tokens",
        "output_tokens",
        "total_tokens",
    ]

    token_summary = {
        field: _sum_known(records, field)
        for field in token_fields
    }

    cost_values = [
        _safe_number(row.get("estimated_cost_usd"))
        for row in records
    ]
    known_costs = [value for value in cost_values if value is not None]

    model_stats = defaultdict(list)
    error_counts = Counter()

    for row in records:
        model = row.get("model") or "unknown"
        model_stats[model].append(row)

        if str(row.get("status", "")).lower() in {"failed", "error"}:
            error_type = row.get("error_type") or "UnknownError"
            error_counts[error_type] += 1

    by_model = {}

    for model, model_records in sorted(model_stats.items()):
        model_success = sum(
            str(row.get("status", "")).lower()
            in {"success", "succeeded"}
            for row in model_records
        )

        model_failed = sum(
            str(row.get("status", "")).lower()
            in {"failed", "error"}
            for row in model_records
        )

        model_costs = [
            _safe_number(row.get("estimated_cost_usd"))
            for row in model_records
        ]
        model_known_costs = [
            value for value in model_costs if value is not None
        ]

        by_model[model] = {
            "requests": len(model_records),
            "successful_requests": model_success,
            "failed_requests": model_failed,
            "estimated_cost_usd": sum(model_known_costs),
            "cost_records_with_usage": len(model_known_costs),
            "cost_records_unknown": (
                len(model_costs) - len(model_known_costs)
            ),
        }

    return {
        "summary": {
            "total_requests": total_requests,
            "successful_requests": len(successful),
            "failed_requests": len(failed),
            "other_status_requests": other,
            "success_rate": (
                round(len(successful) / total_requests * 100, 2)
                if total_requests else 0.0
            ),
            "estimated_cost_usd": sum(known_costs),
            "cost_records_with_usage": len(known_costs),
            "cost_records_unknown": total_requests - len(known_costs),
            "malformed_lines": malformed_lines,
        },
        "token_usage": token_summary,
        "by_model": by_model,
        "errors": dict(error_counts.most_common()),
    }


def render_markdown(report):
    """Render an aggregated report as Markdown."""
    summary = report["summary"]
    tokens = report["token_usage"]

    lines = [
        "# Generation Usage Report",
        "",
        "## 1. Request Summary",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Total requests | {summary['total_requests']} |",
        f"| Successful requests | {summary['successful_requests']} |",
        f"| Failed requests | {summary['failed_requests']} |",
        f"| Other status requests | {summary['other_status_requests']} |",
        f"| Success rate | {summary['success_rate']}% |",
        f"| Estimated cost (USD) | ${summary['estimated_cost_usd']:.8f} |",
        f"| Requests with unknown cost | {summary['cost_records_unknown']} |",
        f"| Malformed log lines | {summary['malformed_lines']} |",
        "",
        "## 2. Token Usage",
        "",
        "| Token type | Total known tokens | Known records | Unknown records |",
        "|---|---:|---:|---:|",
    ]

    for field, values in tokens.items():
        lines.append(
            f"| {field} | {values['total']} "
            f"| {values['known_records']} "
            f"| {values['unknown_records']} |"
        )

    lines.extend([
        "",
        "## 3. Usage by Model",
        "",
        "| Model | Requests | Success | Failed | Estimated cost (USD) |",
        "|---|---:|---:|---:|---:|",
    ])

    for model, values in report["by_model"].items():
        lines.append(
            f"| {model} | {values['requests']} "
            f"| {values['successful_requests']} "
            f"| {values['failed_requests']} "
            f"| ${values['estimated_cost_usd']:.8f} |"
        )

    lines.extend([
        "",
        "## 4. Failed Request Error Types",
        "",
    ])

    if report["errors"]:
        lines.extend([
            "| Error type | Count |",
            "|---|---:|",
        ])

        for error_type, count in report["errors"].items():
            lines.append(f"| {error_type} | {count} |")
    else:
        lines.append("No failed requests recorded.")

    lines.extend([
        "",
        "## 5. Notes",
        "",
        "- Cost is an estimate based on usage records, not a billing statement.",
        "- Missing token or cost information is reported as unknown.",
        "- Failed requests are included in request statistics.",
        "- Prompts, retrieved evidence and API keys are not included.",
        "",
    ])

    return "\n".join(lines)


def generate_usage_report(
    log_path=DEFAULT_LOG_PATH,
    json_report_path=DEFAULT_JSON_REPORT,
    markdown_report_path=DEFAULT_MD_REPORT,
):
    """Generate JSON and Markdown usage reports."""
    records, malformed_lines = load_usage_records(log_path)

    report = build_usage_report(records, malformed_lines)

    json_path = Path(json_report_path)
    markdown_path = Path(markdown_report_path)

    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)

    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    markdown_path.write_text(
        render_markdown(report),
        encoding="utf-8",
    )

    return report
