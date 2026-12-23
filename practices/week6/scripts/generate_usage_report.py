
from pathlib import Path
import sys

# Add Week 5 project root to Python import path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.usage_report import generate_usage_report


def main():
    report = generate_usage_report()
    summary = report["summary"]

    print("Generation Usage Report")
    print("-----------------------")
    print(f"Total requests : {summary['total_requests']}")
    print(f"Successful     : {summary['successful_requests']}")
    print(f"Failed         : {summary['failed_requests']}")
    print(f"Success rate   : {summary['success_rate']}%")
    print(f"Estimated cost : ${summary['estimated_cost_usd']:.8f}")

    print("\nGenerated:")
    print("- evidence/generation_usage_report.json")
    print("- evidence/generation_usage_report.md")


if __name__ == "__main__":
    main()
