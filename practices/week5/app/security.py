
ALLOWED_TOOLS = {"get_project_info", "get_sprint_issues", "get_issue_details"}
WRITE_TERMS = ("create a jira issue", "create jira issue", "create a jira ticket", "create issue", "edit issue", "update issue", "delete issue", "close issue",
               "assign issue", "comment on issue", "transition issue", "tạo ticket", "sửa issue",
               "xóa issue", "đóng issue", "gán issue", "cập nhật issue")
class UnauthorizedActionError(PermissionError): pass
def ensure_read_only_request(text):
    if any(term in text.casefold() for term in WRITE_TERMS):
        raise UnauthorizedActionError("Read-only agent: Jira write operations are forbidden.")
def ensure_allowed_tool(name):
    if name not in ALLOWED_TOOLS:
        raise UnauthorizedActionError(f"Tool is not allow-listed: {name}")
