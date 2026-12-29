"""Centralized usage aggregation for Week 3, Week 4, Week 5 and Week 6 JSONL ledgers.

This module is read-only: each week remains responsible for recording its own
API calls. Week 6 normalizes those records and produces a combined report.
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()

# Paths are configurable because the three practice projects may live in
# different folders on the user's machine. Relative paths use the current
# working directory (normally the Week 6 project root).
DEFAULT_SOURCES = {
    "week3": {
        "embedding": os.getenv(
            "WEEK3_EMBEDDING_USAGE_LOG_PATH",
            "../week3/evidence/embedding_usage.jsonl",
        ),
    },
    "week4": {
        # Week 4 can make both embedding and generation calls. Leave the
        # embedding path empty unless Week 4 has its own separate ledger.
        "embedding": os.getenv("WEEK4_EMBEDDING_USAGE_LOG_PATH", ""),
        "generation": os.getenv(
            "WEEK4_GENERATION_USAGE_LOG_PATH",
            "../week4/evidence/generation_usage.jsonl",
        ),
    },
    "week5": {
        "generation": os.getenv(
            "WEEK5_GENERATION_USAGE_LOG_PATH",
            "../week5/evidence/generation_usage.jsonl",
        ),
    },
    "week6": {
        # Week 6 owns its report-generation ledger. This is the default
        # location when the command is run from the Week 6 project root.
        "generation": os.getenv(
            "WEEK6_GENERATION_USAGE_LOG_PATH",
            "evidence/generation_usage.jsonl",
        ),
    },
}

SUCCESS_STATUSES = {"success", "succeeded"}
FAILED_STATUSES = {"failed", "error"}


def _number(value: Any) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        return None
    return value


def _load_jsonl(path: Path) -> tuple[list[dict[str, Any]], int]:
    if not path.exists() or not path.is_file():
        return [], 0
    rows: list[dict[str, Any]] = []
    malformed = 0
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            try:
                item = json.loads(line)
                if isinstance(item, dict):
                    rows.append(item)
                else:
                    malformed += 1
            except json.JSONDecodeError:
                malformed += 1
    return rows, malformed


def _normalize(week: str, service: str, row: dict[str, Any]) -> dict[str, Any]:
    """Map Week 3 embedding and Week 4/5 generation schemas to one schema."""
    is_embedding = service == "embedding"
    input_tokens = row.get("prompt_tokens") if is_embedding else row.get("input_tokens")
    if input_tokens is None and not is_embedding:
        input_tokens = row.get("prompt_tokens")

    output_tokens = None if is_embedding else row.get("output_tokens", row.get("completion_tokens"))
    total_tokens = row.get("total_tokens")
    if total_tokens is None and input_tokens is not None and (is_embedding or output_tokens is not None):
        total_tokens = input_tokens if is_embedding else input_tokens + output_tokens

    # Week 4 generation records may contain actual_cost_usd as well as
    # estimated_cost_usd. Prefer actual provider usage cost when available.
    cost = row.get("actual_cost_usd")
    if cost is None:
        cost = row.get("estimated_cost_usd")

    return {
        "week": week,
        "service": service,
        "provider": row.get("provider", "openai"),
        "endpoint": row.get("endpoint", "embeddings" if is_embedding else "chat.completions"),
        "operation": row.get("operation", "unknown"),
        "model": row.get("model", "unknown"),
        "timestamp": row.get("timestamp"),
        "request_id": row.get("request_id"),
        "status": str(row.get("status", "unknown")).lower(),
        "input_tokens": _number(input_tokens),
        "cached_input_tokens": None if is_embedding else _number(row.get("cached_input_tokens")),
        "output_tokens": _number(output_tokens),
        "total_tokens": _number(total_tokens),
        "api_requests": _number(row.get("api_requests", 1)) or 1,
        "cost_usd": _number(cost),
        "error_type": row.get("error_type"),
    }


class TotalUsageManager:
    """Load, normalize, and aggregate usage logs from Weeks 3, 4, 5 and 6."""

    def __init__(self, sources: dict[str, dict[str, str | Path]] | None = None):
        configured = sources or DEFAULT_SOURCES
        self.sources = {
            week: {
                service: Path(path).expanduser()
                for service, path in service_paths.items()
                if path is not None and str(path).strip()
            }
            for week, service_paths in configured.items()
        }

    def load_records(self) -> tuple[list[dict[str, Any]], dict[str, int]]:
        records: list[dict[str, Any]] = []
        malformed_by_source: dict[str, int] = {}
        seen_paths: set[Path] = set()
        seen_request_ids: set[tuple[str, str]] = set()

        for week, service_paths in self.sources.items():
            for service, raw_path in service_paths.items():
                path = raw_path.resolve()
                source_key = f"{week}_{service}"
                # If two environment variables point to the same ledger, read
                # it once rather than double-counting every event.
                if path in seen_paths:
                    malformed_by_source[source_key] = 0
                    continue
                seen_paths.add(path)
                rows, malformed = _load_jsonl(path)
                malformed_by_source[source_key] = malformed
                for row in rows:
                    normalized = _normalize(week, service, row)
                    request_id = normalized.get("request_id")
                    if request_id:
                        dedupe_key = (str(normalized.get("provider")), str(request_id))
                        if dedupe_key in seen_request_ids:
                            continue
                        seen_request_ids.add(dedupe_key)
                    records.append(normalized)

        return records, malformed_by_source

    def build_report(self) -> dict[str, Any]:
        records, malformed = self.load_records()
        successful = [r for r in records if r["status"] in SUCCESS_STATUSES]
        failed = [r for r in records if r["status"] in FAILED_STATUSES]
        known_costs = [r["cost_usd"] for r in records if r["cost_usd"] is not None]

        def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
            cost_values = [r["cost_usd"] for r in rows if r["cost_usd"] is not None]
            result: dict[str, Any] = {
                "requests": len(rows),
                "successful_requests": sum(r["status"] in SUCCESS_STATUSES for r in rows),
                "failed_requests": sum(r["status"] in FAILED_STATUSES for r in rows),
                "unknown_cost_requests": len(rows) - len(cost_values),
                "known_cost_usd": round(sum(cost_values), 12),
            }
            for field in ("input_tokens", "cached_input_tokens", "output_tokens", "total_tokens"):
                values = [r[field] for r in rows if r[field] is not None]
                result[field] = {
                    "total": sum(values),
                    "known_records": len(values),
                    "unknown_records": len(rows) - len(values),
                }
            return result

        by_week: dict[str, Any] = {}
        for week in self.sources:
            week_rows = [r for r in records if r["week"] == week]
            by_week[week] = aggregate(week_rows)

        by_service: dict[str, Any] = {}
        for service in sorted({r["service"] for r in records}):
            by_service[service] = aggregate([r for r in records if r["service"] == service])

        by_model: dict[str, Any] = {}
        for model in sorted({str(r["model"]) for r in records}):
            by_model[model] = aggregate([r for r in records if str(r["model"]) == model])

        errors = Counter(r["error_type"] or "UnknownError" for r in failed)
        total = len(records)
        return {
            "summary": {
                "weeks_included": list(self.sources.keys()),
                "total_api_requests": sum(r["api_requests"] for r in records),
                "total_log_records": total,
                "successful_requests": len(successful),
                "failed_requests": len(failed),
                "other_status_requests": total - len(successful) - len(failed),
                "success_rate_percent": round(len(successful) / total * 100, 2) if total else 0.0,
                "known_cost_usd": round(sum(known_costs), 12),
                "unknown_cost_records": total - len(known_costs),
                "malformed_lines": sum(malformed.values()),
            },
            "by_week": by_week,
            "by_service": by_service,
            "by_model": by_model,
            "errors": dict(errors.most_common()),
            "sources": {
                week: {service: str(path) for service, path in paths.items()}
                for week, paths in self.sources.items()
            },
            "malformed_lines_by_source": malformed,
            "records": records,
        }


def generate_total_usage_report(
    manager: TotalUsageManager | None = None,
    json_path: str | Path = "evidence/total_usage_report.json",
    markdown_path: str | Path = "evidence/total_usage_report.md",
) -> dict[str, Any]:
    report = (manager or TotalUsageManager()).build_report()
    json_path, markdown_path = Path(json_path), Path(markdown_path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path.write_text(render_total_usage_markdown(report), encoding="utf-8")
    return report


def render_total_usage_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# Total API Usage Report — Weeks 3–6", "",
        "## Overall summary", "",
        "| Metric | Value |", "|---|---:|",
        f"| API requests | {summary['total_api_requests']} |",
        f"| Successful requests | {summary['successful_requests']} |",
        f"| Failed requests | {summary['failed_requests']} |",
        f"| Success rate | {summary['success_rate_percent']}% |",
        f"| Known cost (USD) | ${summary['known_cost_usd']:.8f} |",
        f"| Records with unknown cost | {summary['unknown_cost_records']} |",
        f"| Malformed log lines | {summary['malformed_lines']} |", "",
        "## Usage by week", "",
        "| Week | Requests | Success | Failed | Input tokens | Output tokens | Known cost (USD) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for week, values in report["by_week"].items():
        lines.append(
            f"| {week.upper()} | {values['requests']} | {values['successful_requests']} "
            f"| {values['failed_requests']} | {values['input_tokens']['total']} "
            f"| {values['output_tokens']['total']} | ${values['known_cost_usd']:.8f} |"
        )
    lines.extend(["", "## Usage by service", "", "| Service | Requests | Known cost (USD) |", "|---|---:|---:|"])
    for service, values in report["by_service"].items():
        lines.append(f"| {service} | {values['requests']} | ${values['known_cost_usd']:.8f} |")
    lines.extend(["", "## Usage by model", "", "| Model | Requests | Known cost (USD) |", "|---|---:|---:|"])
    for model, values in report["by_model"].items():
        lines.append(f"| {model} | {values['requests']} | ${values['known_cost_usd']:.8f} |")
    lines.extend([
        "", "## Notes", "",
        "- Week 3 embedding prompt_tokens are normalized as input_tokens.",
        "- Generation records use actual_cost_usd when present; estimated_cost_usd is the fallback.",
        "- Week 6 report-generation calls are read from WEEK6_GENERATION_USAGE_LOG_PATH (default: evidence/generation_usage.jsonl).",
        "- Missing token/cost values remain unknown and are not treated as zero usage.",
        "- Failed requests are included in request counts; unknown costs are excluded from known-cost totals.",
        "- Duplicate request IDs from overlapping source files are counted once.",
        "- This report aggregates historical usage; it does not enforce one shared real-time budget across separate applications.",
        "- Prompts, retrieved evidence, and API keys are not collected.", "",
    ])
    return "\n".join(lines)
