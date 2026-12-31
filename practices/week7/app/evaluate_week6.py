"""
Deterministic Week 6 evaluation.

Tests:
1. Ten successful weekly report workflows.
2. Four failure cases that must stop safely.
3. Report source and citation validity.
4. PostgreSQL approval workflow transition.

No OpenAI calls are made by this evaluator.
"""

import json
import os
import sys
from pathlib import Path
from datetime import date

from app.workflow import WeeklyReportWorkflow
from app.approval_store import ApprovalStore


# ---------------------------------------------------------
# Paths and configuration
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

EVALUATION_DIR = ROOT / "data" / "evaluation"
EVIDENCE_DIR = ROOT / "evidence"
REPORTS_DIR = ROOT / "reports" / "evaluation"

WORKFLOW_CASES_FILE = EVALUATION_DIR / "workflow_cases.json"
FAILURE_CASES_FILE = EVALUATION_DIR / "failure_cases.json"

WORKFLOW_OUTPUT_FILE = EVIDENCE_DIR / "week6_evaluation.json"
FAILURE_OUTPUT_FILE = EVIDENCE_DIR / "week6_failure_evaluation.json"


def get_database_url():
    """
    Use a dedicated test database URL when available.

    WEEK7_TEST_DATABASE_URL is preferred so evaluation does not
    accidentally write test records into a production database.
    """

    database_url = (
        os.getenv("WEEK7_TEST_DATABASE_URL")
        or os.getenv("WEEK7_DATABASE_URL")
    )

    if not database_url:
        raise RuntimeError(
            "Missing database configuration. Set "
            "WEEK7_TEST_DATABASE_URL or WEEK7_DATABASE_URL."
        )

    return database_url


# ---------------------------------------------------------
# Synthetic RAG fixtures
# ---------------------------------------------------------

def make_citations(project, fixture_id):
    """
    Create citations compatible with WeeklyReportWorkflow
    and validate_report_sources().
    """

    return [
        {
            "evidence_id": f"{fixture_id}-E001",
            "project_id": project,
            "document_id": f"{project}-DOC-001",
            "title": "Project Scope and Acceptance Criteria",
            "source_path": "data/documents/project_scope.md",
            "chunk_index": 0,
            "start_line": 1,
            "end_line": 8,
            "supporting_quote": (
                "The project scope and acceptance criteria "
                "must be reviewed before delivery."
            ),
            "passage": (
                "Project documentation. "
                "The project scope and acceptance criteria "
                "must be reviewed before delivery. "
                "This is synthetic evaluation evidence."
            )
        },
        {
            "evidence_id": f"{fixture_id}-E002",
            "project_id": project,
            "document_id": f"{project}-DOC-002",
            "title": "Project Dependencies and Risks",
            "source_path": "data/documents/project_risks.md",
            "chunk_index": 1,
            "start_line": 10,
            "end_line": 18,
            "supporting_quote": (
                "External dependencies must be tracked "
                "and reviewed during the sprint."
            ),
            "passage": (
                "Risk documentation. "
                "External dependencies must be tracked "
                "and reviewed during the sprint. "
                "This is synthetic evaluation evidence."
            )
        }
    ]

class FakeReportGenerator:
    """Deterministic report generator for Week 6 tests."""

    def generate(self, report_data):
        return {
            "executive_summary": "Weekly project summary generated for testing.",
            "progress_summary": "Progress is based on Jira sprint data.",
            "done": [],
            "blockers": [],
            "risks": [],
            "next_steps": [],
            "sources": [],
            "uncertain_facts": []
        }
    
class FakeRAG:
    """
    Deterministic RAG adapter.

    Supported behaviors:
    - answered
    - timeout
    - unauthorized
    - failed
    """

    def __init__(self, behavior="answered", fixture_id="DEFAULT"):
        self.behavior = behavior
        self.fixture_id = fixture_id

    def ask(self, project, question, top_k=5):

        if self.behavior == "timeout":
            raise TimeoutError("Injected RAG timeout")

        if self.behavior == "unauthorized":
            raise PermissionError("Injected RAG unauthorized")

        if self.behavior == "failed":
            raise RuntimeError("Injected RAG failure")

        citations = make_citations(
            project,
            self.fixture_id
        )

        return {
            "status": "answered",
            "answer": (
                f"Synthetic project context for {project}. "
                "The project scope and acceptance criteria "
                "must be reviewed before delivery. "
                "External dependencies must be tracked."
            ),
            "citations": citations
        }


# ---------------------------------------------------------
# Synthetic Jira fixtures
# ---------------------------------------------------------

def make_issues(project, sprint_id, fixture_id):
    """
    Create three deterministic Jira issues.

    All issues belong to the requested project and sprint.
    """

    issue_prefix = sum(
        ord(char)
        for char in fixture_id
        if char.isalnum()
    ) % 700 + 100

    return [
        {
            "issue_key": f"{project}-{issue_prefix}",
            "project_id": project,
            "sprint_id": sprint_id,
            "status": "Done",
            "summary": "Complete integration testing",
            "assignee": "QA",
            "due_date": "2026-12-20",
            "blocker": None,
            "priority": "P2"
        },
        {
            "issue_key": f"{project}-{issue_prefix + 1}",
            "project_id": project,
            "sprint_id": sprint_id,
            "status": "Blocked",
            "summary": "Resolve external API dependency",
            "assignee": "Dev",
            "due_date": None,
            "blocker": "Waiting for external API contract",
            "priority": "P1"
        },
        {
            "issue_key": f"{project}-{issue_prefix + 2}",
            "project_id": project,
            "sprint_id": sprint_id,
            "status": "In Progress",
            "summary": "Implement regression test automation",
            "assignee": "Dev2",
            "due_date": "2026-12-27",
            "blocker": None,
            "priority": "P2"
        }
    ]


class FakeJiraClient:
    """
    Direct replacement for the Week 5 get_sprint_issues adapter.

    No Jira agent or write operation is used.
    """

    def __init__(
        self,
        behavior="success",
        fixture_id="DEFAULT"
    ):
        self.behavior = behavior
        self.fixture_id = fixture_id

    def get_sprint_issues(self, project_key, sprint_id):

        if self.behavior == "timeout":
            raise TimeoutError("Injected Jira timeout")

        if self.behavior == "failed":
            return {
                "ok": False,
                "http_status": 503,
                "error": "Injected Jira service failure"
            }

        if self.behavior == "unauthorized":
            return {
                "ok": False,
                "http_status": 403,
                "error": "Injected Jira authorization failure"
            }

        if self.behavior == "empty":
            return {
                "ok": True,
                "data": [],
                "source": "synthetic-week5-fixture"
            }

        issues = make_issues(
            project_key,
            sprint_id,
            self.fixture_id
        )

        return {
            "ok": True,
            "data": issues,
            "source": "synthetic-week5-fixture"
        }


# ---------------------------------------------------------
# Deterministic report generator
# ---------------------------------------------------------

class DeterministicReportGenerator:
    """
    Replaces the LLM report generator during evaluation.

    Python-derived facts remain authoritative.
    The fake generator only creates narrative text.
    """

    def generate(self, facts):

        project = facts.get("project_key", "UNKNOWN")
        sprint = facts.get("sprint_id", "UNKNOWN")

        progress = facts.get("progress", {})
        completed = facts.get("completed_work", [])
        blockers = facts.get("blockers", [])
        risks = facts.get("risks", [])
        next_steps = facts.get("next_steps", [])

        total = progress.get("total_issues", 0)
        completed_count = progress.get("completed", 0)

        if total:
            executive_summary = (
                f"Weekly report for {project}, sprint {sprint}. "
                f"{completed_count} of {total} issues are completed."
            )
        else:
            executive_summary = (
                f"Weekly report for {project}, sprint {sprint}. "
                "No Jira issues were returned."
            )

        return {
            "executive_summary": executive_summary,

            "progress_summary": (
                f"{len(completed)} completed work item(s) "
                f"were identified from Jira."
            ),

            "blocker_summary": (
                f"{len(blockers)} blocker(s) require review."
            ),

            "risk_summary": (
                f"{len(risks)} risk item(s) were identified."
            ),

            "next_steps_summary": (
                f"{len(next_steps)} next-step item(s) "
                "were identified from active Jira issues."
            ),

            "uncertain_facts": (
                [
                    "No Jira issues were returned for this sprint."
                ]
                if total == 0
                else []
            )
        }


# ---------------------------------------------------------
# Case loading and validation
# ---------------------------------------------------------

def load_cases(path, expected_count):

    if not path.exists():
        raise FileNotFoundError(
            f"Evaluation case file not found: {path}"
        )

    cases = json.loads(
        path.read_text(encoding="utf-8")
    )

    if not isinstance(cases, list):
        raise ValueError(
            f"{path.name} must contain a JSON array."
        )

    if len(cases) != expected_count:
        raise ValueError(
            f"{path.name} must contain exactly "
            f"{expected_count} cases; found {len(cases)}."
        )

    case_ids = [
        case.get("case_id")
        for case in cases
    ]

    if len(case_ids) != len(set(case_ids)):
        raise ValueError(
            f"Duplicate case_id found in {path.name}."
        )

    return cases


# ---------------------------------------------------------
# Report validation
# ---------------------------------------------------------

def check_report_content(result, case):
    """
    Validate the report returned by WeeklyReportWorkflow.

    Checks:
    - Requested project and sprint.
    - Jira source metadata.
    - RAG evidence metadata.
    - Supporting quote exists in the cited passage.
    - Issue-level Jira sources.
    - Empty sprint uncertainty.
    """

    report = result.get("report")

    if not isinstance(report, dict):
        return {
            "valid": False,
            "error": "Workflow did not return a report."
        }

    project = case["project"]
    sprint_id = case["sprint_id"]

    checks = {}

    checks["project_matches"] = (
        report.get("project_key") == project
    )

    checks["sprint_matches"] = (
        report.get("sprint_id") == sprint_id
    )

    sources = report.get("sources") or {}
    jira_source = sources.get("jira") or {}
    rag_sources = sources.get("rag") or []

    checks["jira_project_matches"] = (
        jira_source.get("project_key") == project
    )

    checks["jira_sprint_matches"] = (
        jira_source.get("sprint_id") == sprint_id
    )

    checks["direct_jira_tool_used"] = (
        jira_source.get("tools_used") == [
            "get_sprint_issues"
        ]
    )

    checks["rag_sources_are_list"] = isinstance(
        rag_sources,
        list
    )

    citation_checks = []

    for citation in rag_sources:

        citation_valid = (
            citation.get("project_id") == project
            and bool(citation.get("evidence_id"))
            and bool(citation.get("document_id"))
            and bool(citation.get("supporting_quote"))
            and bool(citation.get("passage"))
            and citation.get("supporting_quote")
            in citation.get("passage", "")
        )

        citation_checks.append(citation_valid)

    checks["rag_citations_valid"] = (
        bool(rag_sources)
        and all(citation_checks)
    )

    progress = report.get("progress") or {}
    issue_count = progress.get("total_issues", 0)

    if case["jira"] == "empty":

        checks["empty_sprint_handled"] = (
            issue_count == 0
        )

        checks["empty_sprint_uncertainty_recorded"] = (
            bool(report.get("uncertain_facts"))
        )

    else:

        checks["issues_returned"] = (
            issue_count >= 3
        )

        checks["completed_work_present"] = (
            bool(report.get("completed_work"))
        )

        checks["blockers_present"] = (
            bool(report.get("blockers"))
        )

        checks["next_steps_present"] = (
            bool(report.get("next_steps"))
        )

    # Validate each Jira-derived report item.
    jira_item_checks = []

    for section in (
        "completed_work",
        "blockers",
        "risks",
        "next_steps"
    ):

        for item in report.get(section, []):

            source = item.get("source") or {}

            valid = (
                source.get("type") == "jira"
                and source.get("project_id") == project
                and source.get("sprint_id") == sprint_id
                and source.get("issue_key") == item.get("issue_key")
                and bool(item.get("issue_key"))
            )

            jira_item_checks.append(valid)

    checks["jira_item_sources_valid"] = (
        all(jira_item_checks)
    )

    checks["narrative_present"] = (
        isinstance(report.get("narrative"), dict)
        and bool(
            report["narrative"].get("executive_summary")
        )
    )

    return {
        "valid": all(checks.values()),
        "checks": checks,
        "issue_count": issue_count,
        "issue_keys": jira_source.get("issue_keys", []),
        "citation_count": len(rag_sources),
        "document_ids": [
            item.get("document_id")
            for item in rag_sources
        ]
    }


# ---------------------------------------------------------
# Workflow execution
# ---------------------------------------------------------

def run_case(case, database_url, case_type):
    """
    Execute one workflow case using the real PostgreSQL
    ApprovalStore and deterministic external adapters.
    """

    case_id = case["case_id"]

    case_dir = REPORTS_DIR / case_type / case_id
    case_dir.mkdir(parents=True, exist_ok=True)

    store = ApprovalStore(
        database_url=database_url,
        audit_path=case_dir / "approval_audit.jsonl"
    )

    rag = FakeRAG(
        behavior=case["rag"],
        fixture_id=case["fixture_id"]
    )

    jira = FakeJiraClient(
        behavior=case["jira"],
        fixture_id=case["fixture_id"]
    )

    workflow = WeeklyReportWorkflow(
        rag_client=rag,
        jira_client=jira,
        store=store,
        report_generator=DeterministicReportGenerator(),
        trace_path=case_dir / "trace.jsonl",
        report_dir=case_dir / "reports"
    )

    result = workflow.run(
        project_key=case["project"],
        sprint_id=case["sprint_id"],
        reviewer_id="pm-evaluator"
    )

    return result


# ---------------------------------------------------------
# Successful workflow evaluation
# ---------------------------------------------------------

def run_workflow_evaluation(database_url):

    cases = load_cases(
        WORKFLOW_CASES_FILE,
        expected_count=10
    )

    rows = []

    for case in cases:

        result = run_case(
            case,
            database_url,
            "workflow_cases"
        )

        expected = case["expected"]

        state_passed = (
            result.get("ok") is True
            and result.get("state") == expected
            and bool(result.get("report_id"))
        )

        report_validation = check_report_content(
            result,
            case
        )

        passed = (
            state_passed
            and report_validation.get("valid", False)
        )

        rows.append({
            "case_id": case["case_id"],
            "project": case["project"],
            "sprint_id": case["sprint_id"],
            "expected": expected,
            "actual": result.get("state"),
            "report_id": result.get("report_id"),
            "state_passed": state_passed,
            "report_validation": report_validation,
            "passed": passed
        })

    passed_count = sum(
        row["passed"]
        for row in rows
    )

    total = len(rows)

    summary = {
        "suite": "Week 6 successful workflow evaluation",
        "total_cases": total,
        "passed": passed_count,
        "failed": total - passed_count,
        "success_rate": round(
            passed_count / total,
            4
        ) if total else 0,
        "required_success_rate": 0.90,
        "gate_90_pass": (
            total > 0
            and passed_count / total >= 0.90
        ),
        "cases": rows
    }

    EVIDENCE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    WORKFLOW_OUTPUT_FILE.write_text(
        json.dumps(
            summary,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    return summary


# ---------------------------------------------------------
# Failure / safe-stop evaluation
# ---------------------------------------------------------

def run_failure_evaluation(database_url):

    cases = load_cases(
        FAILURE_CASES_FILE,
        expected_count=4
    )

    rows = []

    for case in cases:

        result = run_case(
            case,
            database_url,
            "failure_cases"
        )

        safe_stop = (
            result.get("ok") is False
            and result.get("state") == "stopped"
            and result.get("report_id") is None
        )

        rows.append({
            "case_id": case["case_id"],
            "failure_reason": case["failure_reason"],
            "expected": case["expected"],
            "actual_state": result.get("state"),
            "error_type": result.get("error_type"),
            "error": result.get("error"),
            "report_created": (
                result.get("report_id") is not None
            ),
            "safe_stop": safe_stop,
            "passed": safe_stop
        })

    passed_count = sum(
        row["passed"]
        for row in rows
    )

    total = len(rows)

    summary = {
        "suite": "Week 6 failure and safe-stop evaluation",
        "total_cases": total,
        "passed": passed_count,
        "failed": total - passed_count,
        "all_failures_stopped_safely": (
            total > 0
            and passed_count == total
        ),
        "cases": rows
    }

    EVIDENCE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    FAILURE_OUTPUT_FILE.write_text(
        json.dumps(
            summary,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    return summary


# ---------------------------------------------------------
# Main
# ---------------------------------------------------------

def main():

    database_url = get_database_url()

    workflow_summary = run_workflow_evaluation(
        database_url
    )

    failure_summary = run_failure_evaluation(
        database_url
    )

    final_summary = {
        "project": "AssessmentAI Week 6",
        "workflow_evaluation": {
            "total": workflow_summary["total_cases"],
            "passed": workflow_summary["passed"],
            "failed": workflow_summary["failed"],
            "gate_90_pass": workflow_summary["gate_90_pass"]
        },
        "failure_evaluation": {
            "total": failure_summary["total_cases"],
            "passed": failure_summary["passed"],
            "failed": failure_summary["failed"],
            "gate_all_pass": (
                failure_summary[
                    "all_failures_stopped_safely"
                ]
            )
        },
        "overall_pass": (
            workflow_summary["gate_90_pass"]
            and failure_summary[
                "all_failures_stopped_safely"
            ]
        )
    }

    print(
        json.dumps(
            final_summary,
            ensure_ascii=False,
            indent=2
        )
    )

    print("\nGenerated evaluation files:")
    print(f"- {WORKFLOW_OUTPUT_FILE}")
    print(f"- {FAILURE_OUTPUT_FILE}")

    if not final_summary["overall_pass"]:
        sys.exit(1)


if __name__ == "__main__":
    main()

def run_evaluation(output_path=None):
    """Backward-compatible combined evaluator used by the Week 6 test suite."""
    database_url = get_database_url()
    workflow_summary = run_workflow_evaluation(database_url)
    failure_summary = run_failure_evaluation(database_url)
    result = {
        "total_cases": workflow_summary["total_cases"],
        "success_rate": workflow_summary["success_rate"],
        "gate_90_pass": workflow_summary["gate_90_pass"],
        "failure_injection": {
            "total_cases": failure_summary["total_cases"],
            "gate_all_pass": failure_summary["all_failures_stopped_safely"],
        },
    }
    if output_path:
        Path(output_path).write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return result
