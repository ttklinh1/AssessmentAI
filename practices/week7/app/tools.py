"""Week 5 read-only Jira tools, with per-run evidence capture for Week 6."""
from contextvars import ContextVar
try:
    from agents import function_tool
except ImportError:  # permits deterministic unit tests without installing the model SDK
    def function_tool(func):
        return func
from app.jira_client import MockJiraClient

_client = MockJiraClient()
_capture = ContextVar("week6_jira_tool_capture", default=None)

def begin_tool_capture():
    return _capture.set([])

def end_tool_capture(token):
    rows = _capture.get() or []
    _capture.reset(token)
    return rows

def _record(name, params, result):
    rows = _capture.get()
    if rows is not None:
        rows.append({"tool_name": name, "parameters": params, "result": result})
    return result

@function_tool
def get_project_info(project_key: str) -> dict:
    """Get project metadata and total issue count for ALPHA, BETA, or GAMMA."""
    key = project_key.strip().upper()
    return _record("get_project_info", {"project_key": key}, _client.get_project_info(key))

@function_tool
def get_sprint_issues(project_key: str, sprint_id: int) -> dict:
    """Get all read-only issues in a project's sprint, including status, owner, due date and blocker."""
    key = project_key.strip().upper()
    return _record("get_sprint_issues", {"project_key": key, "sprint_id": sprint_id},
                   _client.get_sprint_issues(key, sprint_id))

@function_tool
def get_issue_details(issue_key: str) -> dict:
    """Get full details for one issue, for example ALPHA-101. Use for investigating a blocker or risk."""
    key = issue_key.strip().upper()
    return _record("get_issue_details", {"issue_key": key}, _client.get_issue_details(key))

READ_ONLY_TOOLS = [get_project_info, get_sprint_issues, get_issue_details]
