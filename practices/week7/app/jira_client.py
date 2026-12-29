"""HTTP client for the user's FastAPI Mock Jira service."""
import requests
import time
from app.config import JIRA_API_URL, REQUEST_TIMEOUT_SECONDS
from app.access_context import get_allowed_project
from app.trace_logger import TraceLogger
from app.retry import bounded_retry, RetryExhausted

_trace = TraceLogger()

class MockJiraClient:
    def __init__(self, base_url=JIRA_API_URL, timeout=REQUEST_TIMEOUT_SECONDS):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _get(self, path, tool_name, params):
        allowed_project = get_allowed_project()
        headers = {}
        if allowed_project:
            headers["X-Allowed-Project"] = allowed_project
        started = time.perf_counter()
        try:
            response = bounded_retry(
                lambda: requests.get(
                    f"{self.base_url}{path}", headers=headers, timeout=self.timeout,
                ),
                max_attempts=3,
                base_delay=0.2,
                retryable_exceptions=(requests.Timeout, requests.ConnectionError),
            )
            try:
                payload = response.json()
            except ValueError:
                payload = {"detail": response.text[:500]}
            _trace.record_tool_call(
                tool_name, params, status_code=response.status_code,
                result=payload if response.ok else None,
                error=None if response.ok else payload,
                latency_ms=(time.perf_counter() - started) * 1000,
            )
            if not response.ok:
                return {
                    "ok": False,
                    "http_status": response.status_code,
                    "error": payload.get("detail", "Mock Jira request failed")
                             if isinstance(payload, dict) else str(payload),
                    "tool": tool_name,
                    "parameters": params,
                }
            return {"ok": True, "data": payload, "source": "data/jira/issues.json"}
        except (requests.RequestException, RetryExhausted) as exc:
            _trace.record_tool_call(
                tool_name, params, error=f"{type(exc).__name__}: {exc}",
                latency_ms=(time.perf_counter() - started) * 1000,
            )
            return {
                "ok": False,
                "http_status": None,
                "error": f"Cannot reach Mock Jira API: {type(exc).__name__}: {exc}",
                "tool": tool_name,
                "parameters": params,
            }

    def get_project_info(self, project_key: str):
        return self._get(f"/projects/{project_key}", "get_project_info",
                         {"project_key": project_key})

    def get_sprint_issues(self, project_key: str, sprint_id: int):
        return self._get(
            f"/projects/{project_key}/sprints/{sprint_id}/issues",
            "get_sprint_issues",
            {"project_key": project_key, "sprint_id": sprint_id},
        )

    def get_issue_details(self, issue_key: str):
        return self._get(f"/issues/{issue_key}", "get_issue_details",
                         {"issue_key": issue_key})
