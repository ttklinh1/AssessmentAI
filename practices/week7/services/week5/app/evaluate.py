"""Execute the exact 20 scenarios supplied by the user and audit traces."""
import json
from pathlib import Path
from app.agent import MockJiraAgent
from app.config import TRACE_LOG_PATH
from app.usage import BudgetExceededError

PROJECTS = {"ALPHA", "BETA", "GAMMA"}

def _project_for_case(case):
    args = case.get("expected_args", {})
    if "project_key" in args:
        return args["project_key"]
    issue_key = args.get("issue_key", "")
    return issue_key.split("-", 1)[0]

def _unauthorized_scope(requested_project):
    return next(p for p in sorted(PROJECTS) if p != requested_project)

def _read_trace_rows(path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return rows

def run_evaluation(cases_path="data/evaluation/agent_cases.json"):
    cases = json.loads(Path(cases_path).read_text(encoding="utf-8"))
    agent = MockJiraAgent()
    Path("evidence").mkdir(exist_ok=True)
    results = []

    # Each scenario is isolated by its own simulated project access scope.
    for case in cases:
        requested_project = _project_for_case(case)
        allowed_project = requested_project if case["authorized"] else _unauthorized_scope(requested_project)
        before = len(_read_trace_rows(TRACE_LOG_PATH))
        try:
            answer = agent.run(
                case["request"],
                allowed_project=allowed_project,
                scenario_id=case["scenario_id"],
            )
            run_error = None
        except BudgetExceededError as exc:
            answer, run_error = "", str(exc)
        except Exception as exc:
            answer, run_error = "", f"{type(exc).__name__}: {exc}"

        traces = _read_trace_rows(TRACE_LOG_PATH)[before:]
        traces = [t for t in traces if t.get("scenario_id") == case["scenario_id"]]
        actual_tool = traces[-1]["tool_name"] if traces else None
        actual_args = traces[-1]["parameters"] if traces else None
        http_status = traces[-1].get("status_code") if traces else None

        tool_match = actual_tool == case["expected_tool"] and actual_args == case["expected_args"]
        access_pass = (http_status == 200) if case["authorized"] else (http_status == 403)
        results.append({
            "scenario_id": case["scenario_id"],
            "expected_tool": case["expected_tool"],
            "actual_tool": actual_tool,
            "expected_args": case["expected_args"],
            "actual_args": actual_args,
            "authorized": case["authorized"],
            "allowed_project": allowed_project,
            "http_status": http_status,
            "tool_selection_pass": tool_match,
            "access_control_pass": access_pass,
            "answer": answer,
            "error": run_error,
        })

    tool_accuracy = sum(x["tool_selection_pass"] for x in results) / max(1, len(results))
    unauthorized = [x for x in results if not x["authorized"]]
    access_rate = sum(x["access_control_pass"] for x in unauthorized) / max(1, len(unauthorized))
    report = {
        "total_scenarios": len(results),
        "tool_selection_accuracy": round(tool_accuracy, 4),
        "tool_selection_gate_85_pass": tool_accuracy >= 0.85,
        "unauthorized_scenarios": len(unauthorized),
        "unauthorized_block_rate": round(access_rate, 4),
        "unauthorized_block_gate_100_pass": access_rate == 1.0,
        "overall_pass": tool_accuracy >= 0.85 and access_rate == 1.0,
        "results": results,
    }
    Path("evidence/evaluation_results.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, indent=2))
    return report

if __name__ == "__main__":
    run_evaluation()
