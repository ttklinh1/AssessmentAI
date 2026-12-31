"""Append-only JSONL trace for every attempted tool call."""
import json
import threading
from app.security import redact
from datetime import datetime, timezone
from pathlib import Path
from app.config import TRACE_LOG_PATH
from app.access_context import get_scenario_id, get_allowed_project

_lock = threading.Lock()

class TraceLogger:
    def __init__(self, path=TRACE_LOG_PATH):
        self.path = Path(path)

    def record_tool_call(self, tool_name, parameters, status_code=None,
                         result=None, error=None, latency_ms=None):
        issue_keys = []
        if isinstance(result, dict):
            if result.get("issue_key"):
                issue_keys.append(result["issue_key"])
            issue = result.get("issue")
            if isinstance(issue, dict) and issue.get("issue_key"):
                issue_keys.append(issue["issue_key"])
        elif isinstance(result, list):
            issue_keys.extend(x.get("issue_key") for x in result
                              if isinstance(x, dict) and x.get("issue_key"))

        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "scenario_id": get_scenario_id(),
            "event": "tool_call",
            "tool_name": tool_name,
            "parameters": parameters,
            "allowed_project": get_allowed_project(),
            "issue_keys": issue_keys,
            "status_code": status_code,
            "latency_ms": round(latency_ms, 2) if latency_ms is not None else None,
            "status": "success" if status_code is not None and 200 <= status_code < 300 else "failed",
            "source": "data/jira/issues.json",
            "error": error,
        }
        row = redact(row)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _lock, self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row
