"""Generate a combined Week 3–6 API usage report."""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.total_usage import generate_total_usage_report


if __name__ == "__main__":
    report = generate_total_usage_report()
    summary = report["summary"]
    print("Total usage report generated:")
    print("  evidence/total_usage_report.json")
    print("  evidence/total_usage_report.md")
    print(f"API requests: {summary['total_api_requests']}")
    print(f"Known cost: ${summary['known_cost_usd']:.8f}")
    print(f"Unknown-cost records: {summary['unknown_cost_records']}")
