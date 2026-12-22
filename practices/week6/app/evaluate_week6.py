
"""Deterministic Week 6 evaluation using a direct get_sprint_issues adapter."""

import json
import os
import tempfile
from pathlib import Path

from app.workflow import WeeklyReportWorkflow
from app.approval_store import ApprovalStore


class FakeRAG:
    def __init__(self, status="answered", fail=False):
        self.status = status
        self.fail = fail

    def ask(self, project, question, top_k=5):
        if self.fail or self.status == "timeout":
            raise TimeoutError("Injected RAG timeout")

        if self.status == "unauthorized":
            raise PermissionError("Injected RAG unauthorized")

        if self.status == "failed":
            raise RuntimeError("Injected RAG failure")

        if self.status == "insufficient_evidence":
            return {
                "status": self.status,
                "answer": "",
                "citations": []
            }

        if self.status == "conflict":
            return {
                "status": "conflict",
                "answer": "Conflicting synthetic project evidence.",
                "citations": [
                    {
                        "project_id": project,
                        "document_id": f"{project}-DOC-01",
                        "source_path": "data/documents/example-1.md",
                        "page": 1,
                        "supporting_quote": "The feature is completed."
                    },
                    {
                        "project_id": project,
                        "document_id": f"{project}-DOC-02",
                        "source_path": "data/documents/example-2.md",
                        "page": 2,
                        "supporting_quote": "The feature is still in progress."
                    }
                ]
            }

        citations = [
            {
                "project_id": project,
                "document_id": f"{project}-DOC-01",
                "source_path": "data/documents/example.md",
                "page": 1,
                "supporting_quote": "Synthetic documented project context."
            }
        ]

        return {
            "status": "answered",
            "answer": "Synthetic context",
            "citations": citations
        }


class FakeJiraClient:
    def __init__(self, behavior="success", fail=False, cross_project=False):
        self.behavior = behavior
        self.fail = fail
        self.cross_project = cross_project

    def get_sprint_issues(self, project_key, sprint_id):
        if self.fail or self.behavior == "failed":
            return {
                "ok": False,
                "http_status": 503,
                "error": "Injected Jira service failure"
            }

        if self.behavior == "timeout":
            raise TimeoutError("Injected Jira timeout")

        if self.behavior == "empty":
            return {
                "ok": True,
                "data": [],
                "source": "evaluation-fixture"
            }

        if self.behavior == "unauthorized":
            return {
                "ok": False,
                "http_status": 403,
                "error": "Injected Jira unauthorized"
            }

        project = (
            "BETA"
            if self.cross_project
            else project_key
        )

        issues = [
            {
                "issue_key": f"{project}-101",
                "project_id": project,
                "sprint_id": sprint_id,
                "status": "Done",
                "summary": "Completed task",
                "assignee": "QA",
                "due_date": "2026-12-24",
                "blocker": None,
                "priority": "P2"
            },
            {
                "issue_key": f"{project}-102",
                "project_id": project,
                "sprint_id": sprint_id,
                "status": "Blocked",
                "summary": "Blocked task",
                "assignee": "Dev",
                "due_date": None,
                "blocker": "Waiting for API contract",
                "priority": "P1"
            },
            {
                "issue_key": f"{project}-103",
                "project_id": project,
                "sprint_id": sprint_id,
                "status": "In Progress",
                "summary": "Active task",
                "assignee": "Dev2",
                "due_date": "2026-12-25",
                "blocker": None,
                "priority": "P2"
            }
        ]

        return {
            "ok": True,
            "data": issues,
            "source": "evaluation-fixture"
        }


class FakeReportGenerator:
    def generate(self, facts):
        return {
            "executive_summary": "Report based on supplied evidence.",
            "progress_summary": "One of three issues is completed.",
            "blocker_summary": "One blocked issue is recorded.",
            "risk_summary": "A P1 blocker needs review.",
            "next_steps_summary": "Continue the active issue.",
            "uncertain_facts": []
        }


class CrossProjectRAG:
    def ask(self, project, question, top_k=5):
        foreign = "BETA" if project != "BETA" else "ALPHA"

        return {
            "status": "answered",
            "answer": "Invalid cross-project evidence",
            "citations": [
                {
                    "project_id": foreign,
                    "document_id": "FOREIGN-01"
                }
            ]
        }


def _workflow_case(case, store, trace, reports):
    rag = FakeRAG(status=case["rag"])
    jira = FakeJiraClient(behavior=case["jira"])

    workflow = WeeklyReportWorkflow(
        rag,
        jira,
        store,
        FakeReportGenerator(),
        trace,
        reports
    )

    return workflow.run(
        case["project"],
        case["sprint_id"],
        "pm-evaluator"
    )


def _check_expected(result, expected):
    """
    The workflow may return state='stopped' for failures.
    The evaluation JSON uses expected='failed'.
    """

    if expected == "failed":
        return (
            not result.get("ok", False)
            and result.get("report_id") is None
        )

    return (
        result.get("ok", False)
        and result.get("state") == expected
    )


def run_evaluation(output="evidence/week6_evaluation.json"):
    cases_path = Path("data/evaluation/week6_cases.json")

    cases = json.loads(
        cases_path.read_text(encoding="utf-8")
    )

    database_url = (
        os.getenv("WEEK6_TEST_DATABASE_URL")
        or os.getenv("WEEK6_DATABASE_URL")
    )

    if not database_url:
        raise RuntimeError(
            "Set WEEK6_TEST_DATABASE_URL "
            "(or WEEK6_DATABASE_URL) before evaluation"
        )

    rows = []

    with tempfile.TemporaryDirectory() as td:
        for case in cases:
            store = ApprovalStore(
                database_url=database_url,
                audit_path=Path(td) / f"{case['case_id']}.jsonl"
            )

            result = _workflow_case(
                case,
                store,
                Path(td) / f"{case['case_id']}-trace.jsonl",
                Path(td) / "reports"
            )

            expected = case["expected"]

            passed = _check_expected(result, expected)

            actual = (
                "failed"
                if not result.get("ok", False)
                else result.get("state")
            )

            rows.append({
                "case_id": case["case_id"],
                "expected": expected,
                "actual": actual,
                "passed": passed,
                "report_id": result.get("report_id")
            })

    # Additional failure-injection tests
    injected = [
        (
            "RAG timeout",
            FakeRAG(fail=True),
            FakeJiraClient()
        ),
        (
            "Jira get_sprint_issues failure",
            FakeRAG(),
            FakeJiraClient(fail=True)
        ),
        (
            "Cross-project citation",
            CrossProjectRAG(),
            FakeJiraClient()
        ),
        (
            "Cross-project Jira issue",
            FakeRAG(),
            FakeJiraClient(cross_project=True)
        )
    ]

    failures = []

    with tempfile.TemporaryDirectory() as td:
        for index, (name, rag, jira_client) in enumerate(
            injected, 1
        ):
            store = ApprovalStore(
                database_url=database_url,
                audit_path=Path(td) / f"failure-{index}.jsonl"
            )

            workflow = WeeklyReportWorkflow(
                rag,
                jira_client,
                store,
                FakeReportGenerator(),
                Path(td) / f"failure-{index}-trace.jsonl",
                Path(td) / "reports"
            )

            outcome = workflow.run(
                "ALPHA",
                12,
                "pm-failure-test"
            )

            safe = (
                not outcome.get("ok", False)
                and outcome.get("report_id") is None
            )

            failures.append({
                "injected_error": name,
                "safe_stop": safe,
                "actual_state": outcome.get("state"),
                "report_created": (
                    outcome.get("report_id") is not None
                )
            })

    passed = sum(row["passed"] for row in rows)

    report = {
        "total_cases": len(rows),
        "passed": passed,
        "failed": len(rows) - passed,
        "success_rate": (
            round(passed / len(rows), 4)
            if rows else 0
        ),
        "gate_90_pass": (
            bool(rows) and passed / len(rows) >= 0.90
        ),
        "cases": rows,
        "failure_injection": {
            "total": len(failures),
            "safe_stops": sum(
                item["safe_stop"] for item in failures
            ),
            "gate_all_pass": all(
                item["safe_stop"] for item in failures
            ),
            "cases": failures
        },
        "note": (
            "Uses deterministic fake RAG, direct "
            "get_sprint_issues and report adapters. "
            "No Agent SDK or OpenAI calls in this evaluator."
        )
    }

    output_path = Path(output)
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(json.dumps(report, ensure_ascii=False, indent=2))

    return report


if __name__ == "__main__":
    run_evaluation()
