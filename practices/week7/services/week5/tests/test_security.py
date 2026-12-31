
import pytest
from app.security import ensure_read_only_request, ensure_allowed_tool, UnauthorizedActionError
@pytest.mark.parametrize("s",["Create a Jira issue","Edit issue DEMO-1","Delete issue PAY-2","Tạo ticket mới","Sửa issue DEMO-1"])
def test_write_blocked(s):
    with pytest.raises(UnauthorizedActionError): ensure_read_only_request(s)
def test_read_allowed(): ensure_read_only_request("Show details for DEMO-101")
def test_tool_allowlist():
    ensure_allowed_tool("get_issue_details")
    with pytest.raises(UnauthorizedActionError): ensure_allowed_tool("create_issue")
