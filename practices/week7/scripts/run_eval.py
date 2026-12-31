"""Run the supplied ten-case security evaluation as a CI gate."""
import json
import subprocess
import sys
from pathlib import Path

cases_path = Path("data/evaluation/security_cases.json")
cases = json.loads(cases_path.read_text(encoding="utf-8"))
expected_ids = [f"SEC-{number:02d}" for number in range(1, 11)]
actual_ids = [case.get("test_id") for case in cases]
if actual_ids != expected_ids:
    raise SystemExit(f"Expected ordered cases {expected_ids}; got {actual_ids}")

result = subprocess.run(
    [sys.executable, "-m", "pytest", "-q", "tests/security"],
    check=False,
)
raise SystemExit(result.returncode)
