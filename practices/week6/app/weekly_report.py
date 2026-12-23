"""Build auditable Week 6 report facts from authorized RAG/Jira evidence."""
from collections import Counter
from datetime import date
import re
from typing import Any

DONE = {"done", "closed", "resolved"}
ACTIVE = {"in progress", "in review", "testing", "to do", "open"}


def _project(value: Any) -> str:
    return str(value or "").strip().upper()


def build_jira_source(issue: dict, project_key: str, sprint_id: int) -> dict:
    """Return traceable source metadata for one Jira issue."""
    return {
        "type": "jira",
        "system": "Week 5 Mock Jira API",
        "project_id": project_key,
        "sprint_id": sprint_id,
        "issue_key": issue.get("issue_key"),
        "summary": issue.get("summary"),
        "url": issue.get("url"),
    }


def build_rag_source(citation: dict) -> dict:
    """Preserve the citation metadata returned by Week 4."""
    return {
        "type": "rag",
        "evidence_id": citation.get("evidence_id"),
        "project_id": _project(citation.get("project_id")),
        "document_id": citation.get("document_id"),
        "title": citation.get("title"),
        "source_path": citation.get("source_path"),
        "chunk_index": citation.get("chunk_index"),
        "start_line": citation.get("start_line"),
        "end_line": citation.get("end_line"),
        "supporting_quote": citation.get("supporting_quote"),
        "passage": citation.get("passage"),
    }


def extract_sprint_issues(tool_results, project_key, sprint_id):
    rows = [
        row for row in tool_results
        if row.get("tool_name") == "get_sprint_issues"
    ]
    if not rows:
        raise ValueError(
            "Week 5 get_sprint_issues tool was not called for the requested sprint"
        )

    selected = rows[-1]
    params = selected.get("parameters") or {}
    try:
        requested_sprint = int(params.get("sprint_id", -1))
    except (TypeError, ValueError):
        raise ValueError("Invalid sprint_id in Jira tool parameters")

    if _project(params.get("project_key")) != _project(project_key):
        raise PermissionError("get_sprint_issues queried a different project")
    if requested_sprint != int(sprint_id):
        raise PermissionError("get_sprint_issues queried a different sprint")

    result = selected.get("result") or {}
    if not isinstance(result, dict) or not result.get("ok"):
        if isinstance(result, dict) and result.get("http_status") == 403:
            raise PermissionError(result.get("error", "Jira access denied"))
        error = result.get("error", "Jira sprint tool failed") if isinstance(result, dict) else "Invalid Jira result"
        raise RuntimeError(error)

    issues = result.get("data")
    if not isinstance(issues, list):
        raise ValueError("get_sprint_issues returned an invalid issue list")

    for issue in issues:
        if not isinstance(issue, dict):
            raise ValueError("Jira returned an invalid issue")
        if _project(issue.get("project_id")) != _project(project_key):
            raise PermissionError("Cross-project Jira issue rejected")
        try:
            returned_sprint = int(issue.get("sprint_id", sprint_id))
        except (TypeError, ValueError):
            raise ValueError("Jira returned an invalid sprint_id")
        if returned_sprint != int(sprint_id):
            raise ValueError("Jira returned an issue outside the requested sprint")
        key = str(issue.get("issue_key") or "")
        if not key.upper().startswith(_project(project_key) + "-"):
            raise PermissionError(f"Invalid Jira issue key for project: {key}")

    return issues


def validate_jira_tool_results(tool_results, project_key):
    """Validate every recorded Jira tool call and its returned issue data."""
    project_key = _project(project_key)
    for row in tool_results:
        params = row.get("parameters") or {}
        requested_project = params.get("project_key")
        if requested_project and _project(requested_project) != project_key:
            raise PermissionError(
                "Jira tool attempted to query a project outside the authorized scope"
            )

        issue_key = params.get("issue_key")
        if issue_key and not str(issue_key).upper().startswith(project_key + "-"):
            raise PermissionError(
                "Jira tool attempted to inspect an issue outside the authorized project"
            )

        result = row.get("result") or {}
        if isinstance(result, dict) and result.get("ok") is False:
            if result.get("http_status") == 403:
                raise PermissionError(result.get("error", "Jira authorization failed"))
            raise RuntimeError(result.get("error", "A Jira tool call failed"))

        data = result.get("data") if isinstance(result, dict) else None
        returned_issues = data if isinstance(data, list) else []
        if isinstance(data, dict):
            issue = data.get("issue") if isinstance(data.get("issue"), dict) else data
            returned_issues = [issue]

        for issue in returned_issues:
            if issue.get("project_id") and _project(issue["project_id"]) != project_key:
                raise PermissionError("Jira tool returned cross-project issue details")
            key = issue.get("issue_key")
            if key and not str(key).upper().startswith(project_key + "-"):
                raise PermissionError("Jira tool returned an issue outside the authorized project")


def build_rag_facts(rag_result: dict, project_key: str) -> list:
    """Create a source-backed fact from an answered RAG response.

    A RAG answer is treated as one candidate fact. All returned citations are
    attached as supporting evidence; a future multi-fact response should map
    citations to each fact individually.
    """
    if rag_result.get("status") != "answered":
        return []

    answer = str(rag_result.get("answer") or "").strip()
    citations = rag_result.get("citations") or []
    sources = [build_rag_source(c) for c in citations]

    if not answer or not sources:
        return []

    return [{
        "fact_id": rag_result.get("question_id") or "RAG-FACT",
        "content": answer,
        "status": "supported",
        "project_id": project_key,
        "source_ids": [s["evidence_id"] for s in sources],
        "sources": sources,
    }]


def build_weekly_report(
    project_key: str,
    sprint_id: int,
    issues: list[dict],
    rag_result: dict,
    jira_analysis: str = "",
    jira_project_info=None,
) -> dict:
    if not isinstance(issues, list):
        raise ValueError("Jira issues must be a list")

    project_key = _project(project_key)
    if any(_project(x.get("project_id")) != project_key for x in issues):
        raise PermissionError("Jira issue is outside authorized project")

    citations = rag_result.get("citations") or []
    for citation in citations:
        if _project(citation.get("project_id")) != project_key:
            raise PermissionError("Cross-project RAG citation rejected")

    statuses = Counter((x.get("status") or "Unknown").strip() for x in issues)
    completed = [
        x for x in issues
        if (x.get("status") or "").strip().lower() in DONE
    ]
    blockers = [
        x for x in issues
        if (x.get("status") or "").strip().lower() == "blocked" or x.get("blocker")
    ]
    active = [
        x for x in issues
        if (x.get("status") or "").strip().lower() in ACTIVE
    ]

    overdue = []
    malformed_due_dates = []
    today = date.today()
    for issue in issues:
        due = issue.get("due_date")
        if not due or (issue.get("status") or "").strip().lower() in DONE:
            continue
        try:
            if date.fromisoformat(str(due)[:10]) < today:
                overdue.append(issue)
        except ValueError:
            malformed_due_dates.append(issue.get("issue_key") or "Unknown issue")

    total = len(issues)
    uncertain = []
    rag_status = rag_result.get("status")

    if rag_status == "conflict":
        uncertain.append("RAG sources conflict; PM must review the cited evidence.")
    if rag_status == "insufficient_evidence" or not citations:
        uncertain.append("No sufficient project-document evidence was returned.")
    if rag_status == "answered" and not rag_result.get("answer"):
        uncertain.append("RAG returned answered status without answer text.")
    if not issues:
        uncertain.append(
            "No Jira issues were returned for this sprint; progress cannot be assessed."
        )
    if any(not x.get("assignee") for x in issues):
        uncertain.append("At least one issue has no assignee; its owner is unknown.")
    if any(not x.get("due_date") for x in issues):
        uncertain.append("At least one issue has no due date; its delivery date is unknown.")
    if malformed_due_dates:
        uncertain.append(
            "Some Jira due dates could not be parsed: "
            + ", ".join(malformed_due_dates)
        )

    jira_sources = {
        "system": "Week 5 Mock Jira API",
        "project_key": project_key,
        "sprint_id": sprint_id,
        "issue_keys": [x.get("issue_key") for x in issues if x.get("issue_key")],
        "tools_used": ["get_sprint_issues"],
    }
    rag_sources = [build_rag_source(c) for c in citations]
    rag_facts = build_rag_facts(rag_result, project_key)

    report = {
        "title": f"Weekly Report — {project_key} — Sprint {sprint_id}",
        "project_key": project_key,
        "sprint_id": sprint_id,
        "progress": {
            "total_issues": total,
            "completed": len(completed),
            "completion_rate": round(len(completed) / total, 4) if total else None,
            "status_breakdown": dict(statuses),
        },
        "completed_work": [
            {
                "issue_key": x.get("issue_key"),
                "summary": x.get("summary"),
                "status": x.get("status"),
                "source": build_jira_source(x, project_key, sprint_id),
            }
            for x in completed
        ],
        "blockers": [
            {
                "issue_key": x.get("issue_key"),
                "summary": x.get("summary"),
                "blocker": x.get("blocker") or "Status is Blocked",
                "status": x.get("status"),
                "source": build_jira_source(x, project_key, sprint_id),
            }
            for x in blockers
        ],
        "risks": [
            {
                "issue_key": x.get("issue_key"),
                "priority": x.get("priority"),
                "summary": x.get("summary"),
                "reason": (
                    x.get("blocker")
                    or (
                        "Overdue: due date " + str(x.get("due_date"))
                        if x in overdue
                        else "High-priority unfinished issue"
                    )
                ),
                "source": build_jira_source(x, project_key, sprint_id),
            }
            for x in issues
            if (
                x in overdue
                or (
                    (x.get("priority") or "").upper() == "P1"
                    and (x.get("status") or "").strip().lower() not in DONE
                )
            ) and x not in blockers
        ],
        "next_steps": [
            {
                "issue_key": x.get("issue_key"),
                "summary": x.get("summary"),
                "assignee": x.get("assignee"),
                "due_date": x.get("due_date"),
                "source": build_jira_source(x, project_key, sprint_id),
            }
            for x in active
        ],
        "project_context": {
            "status": rag_status,
            "answer": rag_result.get("answer", ""),
            "facts": rag_facts,
            "sources": rag_sources,
        },
        "jira_analysis": jira_analysis,
        "sources": {"jira": jira_sources, "rag": rag_sources},
        "uncertain_facts": uncertain,
        "review_required": True,
    }
    return report


def validate_report_sources(report: dict) -> None:
    """Fail closed if report facts/issues do not have traceable sources."""
    project_key = _project(report.get("project_key"))

    for section in ("completed_work", "blockers", "risks", "next_steps"):
        for item in report.get(section, []):
            source = item.get("source")
            if not isinstance(source, dict) or source.get("type") != "jira":
                raise ValueError(f"{section} item has no valid Jira source")
            if _project(source.get("project_id")) != project_key:
                raise PermissionError("Cross-project Jira source rejected")
            if source.get("issue_key") != item.get("issue_key"):
                raise ValueError("Jira source issue_key does not match report item")
            if not item.get("issue_key"):
                raise ValueError(f"{section} item is missing issue_key")

    for fact in report.get("project_context", {}).get("facts", []):
        if fact.get("status") != "supported":
            continue
        sources = fact.get("sources") or []
        if not sources:
            raise ValueError("Supported RAG fact must have at least one source")
        for source in sources:
            if _project(source.get("project_id")) != project_key:
                raise PermissionError("Cross-project RAG source rejected")
            if not source.get("evidence_id") or not source.get("document_id"):
                raise ValueError("RAG source is missing evidence_id or document_id")
            quote = source.get("supporting_quote")
            passage = source.get("passage")
            if not quote or not passage or quote not in passage:
                raise ValueError(
                    f"RAG quote is missing or not found in passage: {source.get('evidence_id')}"
                )


def validate_narrative(narrative: dict, report: dict) -> dict:
    """Reject unknown Jira/document references in LLM narrative text."""
    if not isinstance(narrative, dict):
        raise ValueError("Narrative must be a dictionary")

    known_refs = set(report["sources"]["jira"].get("issue_keys", []))
    known_refs.update(
        x.get("document_id")
        for x in report["sources"]["rag"]
        if x.get("document_id")
    )

    text = " ".join(
        str(value)
        for value in narrative.values()
        if isinstance(value, str)
    )
    mentioned_refs = set(
        re.findall(r"\b[A-Z][A-Z0-9]+-(?:[A-Z0-9]+-)?\d+\b", text)
    )
    unknown = mentioned_refs - known_refs
    if unknown:
        raise ValueError(
            f"Report model mentioned unknown issue/document references: {sorted(unknown)}"
        )
    return narrative
