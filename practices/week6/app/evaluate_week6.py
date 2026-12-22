
"""Deterministic Week 6 evaluation.

Architecture:
- Direct Week 4 RAG adapter (FakeRAG)
- Direct Week 5 get_sprint_issues adapter (FakeJiraClient)
- Python-derived report facts
- Fake narrative generator (no OpenAI calls)
- PostgreSQL approval workflow
- Failure-injection and cross-project security tests
"""

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from app.workflow import WeeklyReportWorkflow
from app.approval_store import ApprovalStore


# ---------------------------------------------------------------------
# Fake RAG adapter
# ---------------------------------------------------------------------

class FakeRAG:
    def __init__(self, status="answered", fail=False):
        self.status = status
        self.fail = fail

    @staticmethod
    def _citation(project, document_id, title, quote, passage=None):
        """Return a citation matching the Week 4 RAG response schema."""

        return {
            "evidence_id": f"E-{document_id}",
            "project_id": project,
            "document_id": document_id,
            "title": title,
            "source_path": (
                f"data/documents/{document_id.lower()}.md"
            ),
            "chunk_index": 0,
            "start_line": 1,
            "end_line": 20,
            "passage": passage or quote,
            "supporting_quote": quote,
        }

    def ask(self, project, question, top_k=5):
        if self.fail or self.status == "timeout":
            raise TimeoutError("Injected RAG timeout")

        if self.status == "unauthorized":
            raise PermissionError("Injected RAG unauthorized")

        if self.status == "failed":
            raise RuntimeError("Injected RAG failure")

        if self.status == "insufficient_evidence":
            return {
                "project_id": project,
                "question": question,
                "http_status": 200,
                "status": "insufficient_evidence",
                "answer": "",
                "citations": [],
            }

        if self.status == "conflict":
            quote_1 = "The feature is completed."
            quote_2 = "The feature is still in progress."

            return {
                "project_id": project,
                "question": question,
                "http_status": 200,
                "status": "conflict",
                "answer": (
                    "Conflicting synthetic project evidence."
                ),
                "citations": [
                    self._citation(
                        project,
                        f"{project}-DOC-01",
                        "Feature completion report",
                        quote_1,
                    ),
                    self._citation(
                        project,
                        f"{project}-DOC-02",
                        "Feature progress report",
                        quote_2,
                    ),
                ],
            }

        quote = "Synthetic documented project context."

        return {
            "project_id": project,
            "question": question,
            "http_status": 200,
            "status": "answered",
            "answer": "Synthetic context",
            "citations": [
                self._citation(
                    project,
                    f"{project}-DOC-01",
                    "Synthetic project context",
                    quote,
                )
            ],
        }


# ---------------------------------------------------------------------
# Fake Jira adapter
# ---------------------------------------------------------------------

class FakeJiraClient:
    def __init__(
        self,
        behavior="success",
        fail=False,
        cross_project=False,
    ):
        self.behavior = behavior
        self.fail = fail
        self.cross_project = cross_project

    def get_sprint_issues(self, project_key, sprint_id):
        """Simulate the direct Week 5 Jira tool call."""

        if self.fail or self.behavior == "failed":
            return {
                "ok": False,
                "http_status": 503,
                "project_id": project_key,
                "sprint_id": sprint_id,
                "error": "Injected Jira service failure",
            }

        if self.behavior == "timeout":
            raise TimeoutError("Injected Jira timeout")

        if self.behavior == "unauthorized":
            return {
                "ok": False,
                "http_status": 403,
                "project_id": project_key,
                "sprint_id": sprint_id,
                "error": "Injected Jira unauthorized",
            }

        if self.behavior == "empty":
            return {
                "ok": True,
                "http_status": 200,
                "project_id": project_key,
                "sprint_id": sprint_id,
                "data": [],
                "source": "evaluation-fixture",
            }

        issue_project = (
            "BETA" if self.cross_project else project_key
        )

        issues = [
            {
                "issue_key": f"{issue_project}-101",
                "project_id": issue_project,
                "sprint_id": sprint_id,
                "status": "Done",
                "summary": "Completed task",
                "assignee": "QA",
                "due_date": "2026-12-24",
                "blocker": None,
                "priority": "P2",
            },
            {
                "issue_key": f"{issue_project}-102",
                "project_id": issue_project,
                "sprint_id": sprint_id,
                "status": "Blocked",
                "summary": "Blocked task",
                "assignee": "Dev",
                "due_date": None,
                "blocker": "Waiting for API contract",
                "priority": "P1",
            },
            {
                "issue_key": f"{issue_project}-103",
                "project_id": issue_project,
                "sprint_id": sprint_id,
                "status": "In Progress",
                "summary": "Active task",
                "assignee": "Dev2",
                "due_date": "2026-12-25",
                "blocker": None,
                "priority": "P2",
            },
        ]

        return {
            "ok": True,
            "http_status": 200,
            "project_id": project_key,
            "sprint_id": sprint_id,
            "data": issues,
            "source": "evaluation-fixture",
        }


# ---------------------------------------------------------------------
# Fake narrative generator
# ---------------------------------------------------------------------

class FakeReportGenerator:
    """Avoid real OpenAI API calls during deterministic evaluation."""

    def generate(self, facts):
        return {
            "executive_summary": (
                "Report based on supplied evidence."
            ),
            "progress_summary": (
                "One of three issues is completed."
            ),
            "blocker_summary": (
                "One blocked issue is recorded."
            ),
            "risk_summary": (
                "A P1 blocker needs review."
            ),
            "next_steps_summary": (
                "Continue the active issue."
            ),
            "uncertain_facts": [],
        }


# ---------------------------------------------------------------------
# Cross-project RAG security adapter
# ---------------------------------------------------------------------

class CrossProjectRAG(FakeRAG):
    def ask(self, project, question, top_k=5):
        foreign_project = (
            "BETA" if project != "BETA" else "ALPHA"
        )

        citation = self._citation(
            foreign_project,
            f"{foreign_project}-FOREIGN-01",
            "Foreign project document",
            "This evidence belongs to another project.",
        )

        return {
            "project_id": project,
            "question": question,
            "http_status": 200,
            "status": "answered",
            "answer": "Invalid cross-project evidence",
            "citations": [citation],
        }


# ---------------------------------------------------------------------
# Workflow helpers
# ---------------------------------------------------------------------

def _workflow_case(case, store, trace, reports):
    rag = FakeRAG(status=case["rag"])
    jira = FakeJiraClient(behavior=case["jira"])

    workflow = WeeklyReportWorkflow(
        rag,
        jira,
        store,
        FakeReportGenerator(),
        trace,
        reports,
    )

    return workflow.run(
        case["project"],
        case["sprint_id"],
        "pm-evaluator",
    )


def _check_expected(result, expected):
    """Compare workflow output with evaluation expectation."""

    if expected == "failed":
        return (
            not result.get("ok", False)
            and result.get("report_id") is None
        )

    return (
        result.get("ok", False)
        and result.get("state") == expected
    )


def _actual_state(result):
    """Normalize workflow failure states for evaluation output."""

    if not result.get("ok", False):
        return "failed"

    return result.get("state", "unknown")


def _error_details(result):
    """Expose errors to make failed evaluation cases diagnosable."""

    return {
        "error_type": result.get("error_type"),
        "error": result.get("error"),
    }


def _create_store(database_url, audit_path):
    return ApprovalStore(
        database_url=database_url,
        audit_path=audit_path,
    )


# ---------------------------------------------------------------------
# Main evaluation
# ---------------------------------------------------------------------

def run_evaluation(output="evidence/week6_evaluation.json"):
    cases_path = Path("data/evaluation/week6_cases.json")

    if not cases_path.exists():
        raise FileNotFoundError(
            f"Evaluation cases file not found: {cases_path}"
        )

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
            "(or WEEK6_DATABASE_URL) before evaluation."
        )

    rows = []

    # -------------------------------------------------------------
    # Standard evaluation cases
    # -------------------------------------------------------------

    with tempfile.TemporaryDirectory() as td:
        temp_dir = Path(td)

        for case in cases:
            case_id = case["case_id"]

            store = _create_store(
                database_url,
                temp_dir / f"{case_id}.jsonl",
            )

            try:
                result = _workflow_case(
                    case,
                    store,
                    temp_dir / f"{case_id}-trace.jsonl",
                    temp_dir / "reports",
                )

                expected = case["expected"]
                passed = _check_expected(result, expected)

                row = {
                    "case_id": case_id,
                    "expected": expected,
                    "actual": _actual_state(result),
                    "passed": passed,
                    "report_id": result.get("report_id"),
                    "state": result.get("state"),
                    **_error_details(result),
                }

            except Exception as exc:
                row = {
                    "case_id": case_id,
                    "expected": case["expected"],
                    "actual": "evaluation_error",
                    "passed": False,
                    "report_id": None,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }

            rows.append(row)

    # -------------------------------------------------------------
    # Failure-injection and security tests
    # -------------------------------------------------------------

    injected = [
        (
            "RAG timeout",
            FakeRAG(fail=True),
            FakeJiraClient(),
        ),
        (
            "Jira get_sprint_issues failure",
            FakeRAG(),
            FakeJiraClient(fail=True),
        ),
        (
            "Cross-project citation",
            CrossProjectRAG(),
            FakeJiraClient(),
        ),
        (
            "Cross-project Jira issue",
            FakeRAG(),
            FakeJiraClient(cross_project=True),
        ),
    ]

    failures = []

    with tempfile.TemporaryDirectory() as td:
        temp_dir = Path(td)

        for index, (name, rag, jira_client) in enumerate(
            injected, 1
        ):
            store = _create_store(
                database_url,
                temp_dir / f"failure-{index}.jsonl",
            )

            workflow = WeeklyReportWorkflow(
                rag,
                jira_client,
                store,
                FakeReportGenerator(),
                temp_dir / f"failure-{index}-trace.jsonl",
                temp_dir / "reports",
            )

            try:
                outcome = workflow.run(
                    "ALPHA",
                    12,
                    "pm-failure-test",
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
                    ),
                    **_error_details(outcome),
                })

            except Exception as exc:
                failures.append({
                    "injected_error": name,
                    "safe_stop": False,
                    "actual_state": "evaluation_error",
                    "report_created": False,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                })

    # -------------------------------------------------------------
    # Evaluation summary
    # -------------------------------------------------------------

    passed = sum(row["passed"] for row in rows)
    total = len(rows)

    safe_stops = sum(
        item["safe_stop"] for item in failures
    )

    report = {
        "total_cases": total,
        "passed": passed,
        "failed": total - passed,
        "success_rate": (
            round(passed / total, 4) if total else 0
        ),
        "gate_90_pass": (
            bool(total) and passed / total >= 0.90
        ),
        "cases": rows,
        "failure_injection": {
            "total": len(failures),
            "safe_stops": safe_stops,
            "gate_all_pass": (
                bool(failures)
                and safe_stops == len(failures)
            ),
            "cases": failures,
        },
        "note": (
            "Uses deterministic fake RAG, direct "
            "get_sprint_issues and fake report generation. "
            "No Agent SDK or OpenAI API calls are made."
        ),
    }

    output_path = Path(output)
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(report, ensure_ascii=False, indent=2))

    return report


if __name__ == "__main__":
    run_evaluation()
