"""Phase 1: server-side project ACL and reviewer assignment."""
import json
import os
import re

from fastapi import HTTPException

from app.auth import AuthenticatedUser

PROJECT_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,19}$")


def normalize_project(project_key: str) -> str:
    if not isinstance(project_key, str):
        raise HTTPException(400, "Invalid project key")
    key = project_key.strip().upper()
    if not PROJECT_RE.fullmatch(key):
        raise HTTPException(400, "Invalid project key")
    return key


def require_project_access(user: AuthenticatedUser, project_key: str) -> str:
    key = normalize_project(project_key)
    if user.role != "admin" and key not in user.projects:
        raise HTTPException(403, "Project access denied")
    return key


def reviewer_mapping() -> dict[str, str]:
    try:
        raw = json.loads(os.getenv("WEEK7_PROJECT_REVIEWERS_JSON", "{}"))
    except json.JSONDecodeError:
        raise RuntimeError("Invalid reviewer mapping configuration") from None
    if not isinstance(raw, dict):
        raise RuntimeError("Reviewer mapping must be an object")
    result = {}
    for project, reviewer in raw.items():
        if not isinstance(project, str) or not isinstance(reviewer, str) or not reviewer.strip():
            raise RuntimeError("Invalid reviewer mapping entry")
        result[normalize_project(project)] = reviewer.strip()
    return result


def require_assigned_reviewer(user: AuthenticatedUser, project_key: str) -> None:
    key = require_project_access(user, project_key)
    if user.role not in {"pm", "admin"}:
        raise HTTPException(403, "Reviewer role required")
    assigned = reviewer_mapping().get(key)
    if assigned is None:
        raise HTTPException(403, "No reviewer assigned")
    if assigned != user.user_id:
        raise HTTPException(403, "Reviewer is not assigned to this project")
