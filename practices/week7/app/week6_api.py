"""Week 6 weekly-report workflow protected by Week 7 authentication and ACL."""
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.approval_gate import ApprovalRequiredError, send_report, update_report
from app.approval_store import ApprovalStore
from app.auth import AuthenticatedUser, get_current_user
from app.observability import Observability
from app.permissions import (
    normalize_project,
    require_assigned_reviewer,
    require_project_access,
    reviewer_mapping,
)
from app.security import redact
from app.workflow import WeeklyReportWorkflow

app = FastAPI(
    title="AssessmentAI — Week 6 Workflow + Week 7 Security",
    version="7.0.0",
)
obs = Observability("evidence/events.jsonl")
_store = None
_workflow = None


def get_store():
    global _store
    if _store is None:
        _store = ApprovalStore()
    return _store


def get_workflow(store=Depends(get_store)):
    global _workflow
    if _workflow is None or _workflow.store is not store:
        _workflow = WeeklyReportWorkflow(store=store)
    return _workflow


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RunRequest(StrictModel):
    project_key: str = Field(min_length=1, max_length=20)
    sprint_id: int = Field(ge=1, le=2_147_483_647)
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("project_key")
    @classmethod
    def validate_project(cls, value):
        return normalize_project(value)


class ReviewRequest(StrictModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    comment: str = Field(default="", max_length=2000)


@app.middleware("http")
async def request_observability(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > 200_000:
        from starlette.responses import JSONResponse
        return JSONResponse(status_code=413, content={"detail": "Request too large"})
    with obs.timed("http_request"):
        response = await call_next(request)
    return response


@app.get("/health")
def health():
    return {"status": "ok", "service": "assessmentai-week6-week7"}


@app.post("/workflows/weekly-report")
def create_weekly_report(
    request: RunRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    workflow: WeeklyReportWorkflow = Depends(get_workflow),
):
    project = require_project_access(user, request.project_key)
    assigned_reviewer = reviewer_mapping().get(project)
    if not assigned_reviewer:
        raise HTTPException(403, "No reviewer is configured for this project")
    result = workflow.run(project, request.sprint_id, assigned_reviewer, top_k=request.top_k)
    obs.emit("report_generation", actor_id=user.user_id, project_key=project,
             report_id=result.get("report_id"), outcome="success" if result.get("ok") else "failure")
    if not result.get("ok"):
        raise HTTPException(status_code=503, detail=redact(result))
    return result


@app.get("/reports")
def list_reports(
    limit: int = Query(default=100, ge=1, le=500),
    user: AuthenticatedUser = Depends(get_current_user),
    store: ApprovalStore = Depends(get_store),
):
    rows = store.list_reports(limit=limit)
    return [row for row in rows if user.role == "admin" or row["project_key"].upper() in user.projects]


@app.get("/reports/{report_id}")
def get_report(
    report_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    store: ApprovalStore = Depends(get_store),
):
    try:
        report = store.get_report(report_id)
    except KeyError:
        raise HTTPException(404, "Report not found") from None
    require_project_access(user, report["project_key"])
    return report


@app.get("/reports/{report_id}/audit")
def get_report_audit(
    report_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    store: ApprovalStore = Depends(get_store),
):
    try:
        report = store.get_report(report_id)
    except KeyError:
        raise HTTPException(404, "Report not found") from None
    require_project_access(user, report["project_key"])
    return {"report_id": report_id, "events": store.list_audit(report_id)}


@app.post("/reports/{report_id}/review")
def review_report(
    report_id: str,
    request: ReviewRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    store: ApprovalStore = Depends(get_store),
):
    try:
        report = store.get_report(report_id)
        require_assigned_reviewer(user, report["project_key"])
        return store.transition(report_id, request.decision, user.user_id,
                                {"comment": request.comment})
    except KeyError:
        raise HTTPException(404, "Report not found") from None
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


@app.post("/reports/{report_id}/send")
def send(
    report_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    store: ApprovalStore = Depends(get_store),
):
    try:
        report = store.get_report(report_id)
        require_project_access(user, report["project_key"])
        return send_report(store, report_id, user.user_id,
                           lambda saved: {"sent": True, "title": saved["report"]["title"]})
    except ApprovalRequiredError as exc:
        raise HTTPException(409, str(exc)) from None
    except KeyError:
        raise HTTPException(404, "Report not found") from None


@app.post("/reports/{report_id}/update")
def update(
    report_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    store: ApprovalStore = Depends(get_store),
):
    try:
        report = store.get_report(report_id)
        require_project_access(user, report["project_key"])
        return update_report(store, report_id, user.user_id,
                             lambda saved: {"updated": True, "title": saved["report"]["title"]})
    except ApprovalRequiredError as exc:
        raise HTTPException(409, str(exc)) from None
    except KeyError:
        raise HTTPException(404, "Report not found") from None


STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC_DIR / "index.html")
