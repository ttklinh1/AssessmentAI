"""Exactly three read-only agent tools, backed by the supplied Mock Jira API."""
from agents import function_tool
from app.jira_client import MockJiraClient

_client = MockJiraClient()

@function_tool
def get_project_info(project_key: str) -> dict:
    """Get project information and issue count for ALPHA, BETA, or GAMMA."""
    return _client.get_project_info(project_key.upper())

@function_tool
def get_sprint_issues(project_key: str, sprint_id: int) -> dict:
    """Get all issues in a project sprint. The supplied dataset uses sprint 12."""
    return _client.get_sprint_issues(project_key.upper(), sprint_id)

@function_tool
def get_issue_details(issue_key: str) -> dict:
    """Get a single Jira issue by key, for example GAMMA-103."""
    return _client.get_issue_details(issue_key.upper())

READ_ONLY_TOOLS = [get_project_info, get_sprint_issues, get_issue_details]
