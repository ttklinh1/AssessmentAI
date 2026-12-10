"""Print a compact cost summary for Week 4 generation usage."""
import json
from pathlib import Path
import sys
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.generation_usage import GenerationUsageTracker
from app.config import settings


def main() -> None:
    tracker = GenerationUsageTracker()
    events = tracker.load()
    summary = tracker.get_summary()
    summary["model"] = "gpt-4o-mini"
    summary["input_price_per_1m_tokens_usd"] = settings.generation_input_price_per_1m_tokens
    summary["cached_input_price_per_1m_tokens_usd"] = settings.generation_cached_input_price_per_1m_tokens
    summary["output_price_per_1m_tokens_usd"] = settings.generation_output_price_per_1m_tokens
    summary["warning_threshold_usd"] = settings.generation_warning_usage_usd
    summary["warning_reached"] = summary["total_generation_cost_usd"] >= settings.generation_warning_usage_usd
    summary["events"] = len(events)

    output = Path("evidence/generation_usage_report.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Report written to {output}")


if __name__ == "__main__":
    main()
