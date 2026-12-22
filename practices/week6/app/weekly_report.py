"""Build auditable facts from authorized RAG/Jira evidence; LLM only adds narrative."""
from collections import Counter
import re
from datetime import date

DONE = {"done", "closed", "resolved"}
ACTIVE = {"in progress", "in review", "testing", "to do", "open"}

def extract_sprint_issues(tool_results, project_key, sprint_id):
    rows = [row for row in tool_results if row.get("tool_name") == "get_sprint_issues"]
    if not rows:
        raise ValueError("Week 5 get_sprint_issues tool was not called for the requested sprint")
    selected = rows[-1]
    params = selected.get("parameters") or {}
    if params.get("project_key") != project_key or int(params.get("sprint_id", -1)) != int(sprint_id):
        raise PermissionError("get_sprint_issues queried a different project or sprint")
    result = selected.get("result") or {}
    if not result.get("ok"):
        if result.get("http_status") == 403:
            raise PermissionError(result.get("error", "Jira access denied"))
        raise RuntimeError(result.get("error", "Jira sprint tool failed"))
    issues = result.get("data")
    if not isinstance(issues, list):
        raise ValueError("get_sprint_issues returned an invalid issue list")
    for issue in issues:
        if issue.get("project_id") != project_key:
            raise PermissionError("Cross-project Jira issue rejected")
        if int(issue.get("sprint_id", sprint_id)) != int(sprint_id):
            raise ValueError("Jira returned an issue outside the requested sprint")
    return issues

def validate_jira_tool_results(tool_results, project_key):
    for row in tool_results:
        params = row.get("parameters") or {}
        requested_project = params.get("project_key")
        if requested_project and requested_project != project_key:
            raise PermissionError("get_sprint_issues attempted to query a project outside the authorized scope")
        issue_key = params.get("issue_key")
        if issue_key and not str(issue_key).upper().startswith(project_key + "-"):
            raise PermissionError("Jira tool attempted to inspect an issue outside the authorized project")
        result = row.get("result") or {}
        if isinstance(result, dict) and result.get("ok") is False:
            if result.get("http_status") == 403:
                raise PermissionError(result.get("error", "Jira authorization failed"))
            raise RuntimeError(result.get("error", "A Jira tool call failed"))
        data = result.get("data") if isinstance(result, dict) else None
        if isinstance(data, dict):
            issue = data.get("issue") if isinstance(data.get("issue"), dict) else data
            if issue.get("project_id") and issue["project_id"] != project_key:
                raise PermissionError("Jira tool returned cross-project issue details")


def build_weekly_report(project_key: str, sprint_id: int, issues: list[dict],
                        rag_result: dict, jira_analysis: str = "", jira_project_info=None) -> dict:
    if not isinstance(issues, list):
        raise ValueError("Jira issues must be a list")
    project_key = project_key.upper()
    if any(x.get("project_id") != project_key for x in issues):
        raise PermissionError("Jira issue is outside authorized project")
    citations = rag_result.get("citations") or []
    for citation in citations:
        if citation.get("project_id") != project_key:
            raise PermissionError("Cross-project RAG citation rejected")
    statuses = Counter((x.get("status") or "Unknown").strip() for x in issues)
    completed = [x for x in issues if (x.get("status") or "").strip().lower() in DONE]
    blockers = [x for x in issues if (x.get("status") or "").strip().lower() == "blocked" or x.get("blocker")]
    active = [x for x in issues if (x.get("status") or "").strip().lower() in ACTIVE]
    overdue = []
    malformed_due_dates = []
    for issue in issues:
        due = issue.get("due_date")
        if not due or (issue.get("status") or "").strip().lower() in DONE:
            continue
        try:
            if date.fromisoformat(str(due)[:10]) < date.today():
                overdue.append(issue)
        except ValueError:
            malformed_due_dates.append(issue.get("issue_key"))
    total = len(issues)
    uncertain = []
    if rag_result.get("status") == "conflict":
        uncertain.append("RAG sources conflict; PM must review both citations.")
    if rag_result.get("status") == "insufficient_evidence" or not citations:
        uncertain.append("No sufficient project-document evidence was returned.")
    if not issues:
        uncertain.append("No Jira issues were returned for this sprint; progress cannot be assessed.")
    if any(not x.get("assignee") for x in issues):
        uncertain.append("At least one issue has no assignee; its owner is unknown.")
    if any(not x.get("due_date") for x in issues):
        uncertain.append("At least one issue has no due date; its delivery date is unknown.")
    if malformed_due_dates:
        uncertain.append("Some Jira due dates could not be parsed: " + ", ".join(malformed_due_dates))
    jira_sources = {"system": "Week 5 Mock Jira API", "project_key": project_key,
                    "sprint_id": sprint_id, "issue_keys": [x.get("issue_key") for x in issues],
                    "tools_used": []}
    rag_sources = [{"project_id": c.get("project_id"), "document_id": c.get("document_id"),
                    "source_path": c.get("source_path"), "page": c.get("page"),
                    "supporting_quote": c.get("supporting_quote")} for c in citations]
    report = {
        "title": f"Weekly Report — {project_key} — Sprint {sprint_id}",
        "project_key": project_key, "sprint_id": sprint_id,
        "progress": {"total_issues": total, "completed": len(completed),
                     "completion_rate": round(len(completed) / total, 4) if total else None,
                     "status_breakdown": dict(statuses)},
        "completed_work": [{"issue_key": x.get("issue_key"), "summary": x.get("summary"),
                             "status": x.get("status"), "source": "Jira"} for x in completed],
        "blockers": [{"issue_key": x.get("issue_key"), "summary": x.get("summary"),
                       "blocker": x.get("blocker") or "Status is Blocked", "status": x.get("status"),
                       "source": "Jira"} for x in blockers],
        "risks": [{"issue_key": x.get("issue_key"), "priority": x.get("priority"),
                   "summary": x.get("summary"),
                   "reason": x.get("blocker") or ("Overdue: due date " + str(x.get("due_date")) if x in overdue else "High-priority unfinished issue"),
                   "source": "Jira"}
                  for x in issues if (x in overdue or ((x.get("priority") or "").upper() == "P1" and (x.get("status") or "").lower() not in DONE)) and x not in blockers],
        "next_steps": [{"issue_key": x.get("issue_key"), "summary": x.get("summary"),
                        "assignee": x.get("assignee"), "due_date": x.get("due_date"),
                        "source": "Jira"} for x in active],
        "project_context": {"status": rag_result.get("status"), "answer": rag_result.get("answer", ""),
                            "sources": rag_sources},
        "jira_analysis": jira_analysis,
        "sources": {"jira": jira_sources, "rag": rag_sources},
        "uncertain_facts": uncertain, "review_required": True,
    }
    return report


def validate_narrative(narrative: dict, report: dict) -> dict:
    """Reject narrative that cites unknown issue keys or document IDs."""
    known_refs = set(report["sources"]["jira"]["issue_keys"])
    known_refs.update(x.get("document_id") for x in report["sources"]["rag"] if x.get("document_id"))
    text = " ".join(str(v) for v in narrative.values() if isinstance(v, str))
    mentioned_refs = set(re.findall(r"\b[A-Z][A-Z0-9]+-(?:[A-Z0-9]+-)?\d+\b", text))
    if not mentioned_refs.issubset(known_refs):
        raise ValueError(f"Report model mentioned unknown issue/document references: {sorted(mentioned_refs-known_refs)}")
    return narrative
