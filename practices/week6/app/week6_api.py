"""Week 6 report and PM approval API. Training demo; protect before deployment."""
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from pydantic import BaseModel, Field
from app.workflow import WeeklyReportWorkflow
from app.approval_store import ApprovalStore
from app.approval_gate import send_report, update_report, ApprovalRequiredError

app = FastAPI(title="AssessmentAI Week 6 Weekly Report & PM Approval", version="2.0.0")
store = ApprovalStore()
workflow = WeeklyReportWorkflow(store=store)

class RunRequest(BaseModel):
    project_key: str = Field(min_length=2, max_length=64)
    sprint_id: int = Field(ge=1)
    reviewer_id: str = Field(min_length=1, max_length=128)

class ReviewRequest(BaseModel):
    reviewer_id: str = Field(min_length=1, max_length=128)
    decision: str
    comment: str = ""

@app.get("/health")
def health():
    return {"status": "ok", "storage": "postgresql"}

@app.post("/workflows/weekly-report")
def create_weekly_report(request: RunRequest):
    result = workflow.run(request.project_key, request.sprint_id, request.reviewer_id)
    if not result["ok"]:
        raise HTTPException(status_code=503, detail=result)
    return result

@app.get("/reports")
def list_reports(limit: int = Query(default=100, ge=1, le=500)):
    return store.list_reports(limit=limit)

@app.get("/reports/{report_id}")
def get_report(report_id: str):
    try:
        return store.get_report(report_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.get("/reports/{report_id}/audit")
def get_report_audit(report_id: str):
    try:
        store.get_report(report_id)
        return {"report_id": report_id, "events": store.list_audit(report_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.post("/reports/{report_id}/review")
def review_report(report_id: str, request: ReviewRequest):
    if request.decision not in {"approved", "rejected"}:
        raise HTTPException(status_code=422, detail="decision must be approved or rejected")
    try:
        return store.transition(report_id, request.decision, request.reviewer_id,
                                {"comment": request.comment})
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

@app.post("/reports/{report_id}/send")
def send(report_id: str, actor_id: str = "demo-sender"):
    try:
        return send_report(store, report_id, actor_id,
                           lambda report: {"sent": True, "title": report["report"]["title"]})
    except ApprovalRequiredError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

@app.post("/reports/{report_id}/update")
def update(report_id: str, actor_id: str = "demo-updater"):
    try:
        return update_report(store, report_id, actor_id,
                             lambda report: {"updated": True, "title": report["report"]["title"]})
    except ApprovalRequiredError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# Serve the responsive Week 6 dashboard from the same origin as the API.
STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC_DIR / "index.html")
