import json
import os
from pathlib import Path
import pytest
from app.workflow import WeeklyReportWorkflow
from app.approval_gate import send_report, update_report, ApprovalRequiredError
from app.approval_store import ApprovalStore
from app.evaluate_week6 import FakeRAG, FakeJiraClient, FakeReportGenerator, run_evaluation
from app.weekly_report import extract_sprint_issues, validate_narrative

class FakeStore:
    def __init__(self): self.rows={}; self.audit=[]; self.counter=0
    def create_draft(self, project_key, sprint_id, report, reviewer_id=None, actor_id="workflow"):
        self.counter += 1; rid=f"W6-TEST-{self.counter}"
        row={"report_id":rid,"project_key":project_key,"sprint_id":sprint_id,
             "state":"draft","reviewer_id":reviewer_id,"report":report}
        self.rows[rid]=row; self.audit.append({"action":"create_draft"}); return dict(row)
    def get_report(self, rid):
        if rid not in self.rows: raise KeyError(rid)
        return dict(self.rows[rid])
    def transition(self, rid, target, actor_id, details=None):
        row=self.rows[rid]; before=row["state"]
        allowed={"draft":{"awaiting_review"},"awaiting_review":{"approved","rejected"},"approved":set(),"rejected":set()}
        if target not in allowed[before]: raise ValueError("invalid transition")
        if target in {"approved","rejected"} and row.get("reviewer_id") and row["reviewer_id"]!=actor_id:
            raise PermissionError("wrong reviewer")
        row["state"]=target; self.audit.append({"action":f"transition:{target}"}); return dict(row)
    def record_approved_action(self, rid, actor_id, action):
        if self.rows[rid]["state"]!="approved": raise PermissionError("not approved")
        self.audit.append({"action":action})
    def list_audit(self, rid): return list(self.audit)

class JiraFailure:
    def get_sprint_issues(self, project_key, sprint_id):
        return {"ok":False,"http_status":503,"error":"Jira unavailable"}
class CrossProjectJira:
    def get_sprint_issues(self, project_key, sprint_id):
        return {"ok":True,"data":[{"issue_key":"BETA-1","project_id":"BETA","sprint_id":sprint_id,"status":"Done"}]}
class ReportGenerationFailure:
    def generate(self, facts): raise RuntimeError("report model unavailable")
class RAGTimeout:
    def ask(self,*args,**kwargs): raise TimeoutError("RAG timeout")
class CrossProjectRAG:
    def ask(self, project, question, top_k=5):
        return {"status":"answered","answer":"leak","citations":[{"project_id":"BETA","document_id":"BETA-01"}]}

def make_workflow(tmp_path, rag=None, jira_client=None, store=None, report_generator=None):
    trace, reports=tmp_path/"trace.jsonl", tmp_path/"reports"
    return WeeklyReportWorkflow(rag or FakeRAG(), jira_client or FakeJiraClient(),
                                store or FakeStore(), report_generator or FakeReportGenerator(), trace, reports)

def test_direct_week5_sprint_tool_is_used_without_full_agent(tmp_path):
    store=FakeStore(); result=make_workflow(tmp_path,store=store).run("ALPHA",12,"pm-01")
    assert result["ok"] and result["state"]=="awaiting_review"
    assert result["jira_tools_used"]==["get_sprint_issues"]
    assert result["report"]["sources"]["jira"]["issue_keys"]
    assert result["report"]["narrative"]["executive_summary"]
    assert (tmp_path/"reports"/f"{result['report_id']}.md").exists()
    trace=[json.loads(x) for x in (tmp_path/"trace.jsonl").read_text().splitlines()]
    assert {x["step"] for x in trace}>={"week4_rag_retrieval_and_answer","week5_get_sprint_issues","week6_llm_report_drafting","persist_and_submit_for_review"}

def test_sprint_tool_failure_stops_without_creating_report(tmp_path):
    result=make_workflow(tmp_path,jira_client=JiraFailure()).run("ALPHA",12,"pm")
    assert not result["ok"] and result["report_id"] is None

def test_cross_project_jira_issue_stops_safely(tmp_path):
    result=make_workflow(tmp_path,jira_client=CrossProjectJira()).run("ALPHA",12,"pm")
    assert not result["ok"] and result["report_id"] is None

def test_report_generation_failure_stops_before_persistence(tmp_path):
    result=make_workflow(tmp_path,report_generator=ReportGenerationFailure()).run("ALPHA",12,"pm")
    assert not result["ok"] and result["report_id"] is None

def test_rag_timeout_stops_without_partial_report(tmp_path):
    result=make_workflow(tmp_path,rag=RAGTimeout()).run("ALPHA",12,"pm")
    assert not result["ok"] and result["report_id"] is None

def test_cross_project_rag_citation_stops_safely(tmp_path):
    result=make_workflow(tmp_path,rag=CrossProjectRAG()).run("ALPHA",12,"pm")
    assert not result["ok"] and result["report_id"] is None

def test_sprint_tool_must_match_requested_project_and_sprint():
    with pytest.raises(PermissionError):
        extract_sprint_issues([{"tool_name":"get_sprint_issues","parameters":{"project_key":"BETA","sprint_id":12},
                               "result":{"ok":True,"data":[]}}],"ALPHA",12)

def test_narrative_rejects_unknown_issue_key():
    from app.weekly_report import validate_narrative
    report={"sources":{"jira":{"issue_keys":["ALPHA-1"]},"rag":[]}}
    with pytest.raises(ValueError):
        validate_narrative({"executive_summary":"ALPHA-999 is complete"},report)

def test_send_and_update_blocked_until_approved():
    store=FakeStore(); draft=store.create_draft("ALPHA",12,{"title":"draft"},"pm")
    called=[]
    with pytest.raises(ApprovalRequiredError): send_report(store,draft["report_id"],"sender",lambda r:called.append(1))
    assert not called
    store.transition(draft["report_id"],"awaiting_review","workflow")
    store.transition(draft["report_id"],"approved","pm")
    assert send_report(store,draft["report_id"],"sender",lambda r:{"sent":True})["status"]=="completed"
    assert update_report(store,draft["report_id"],"editor",lambda r:{"updated":True})["status"]=="completed"

def test_rejected_report_cannot_send():
    store=FakeStore(); draft=store.create_draft("ALPHA",12,{"title":"draft"},"pm")
    store.transition(draft["report_id"],"awaiting_review","workflow")
    store.transition(draft["report_id"],"rejected","pm")
    with pytest.raises(ApprovalRequiredError): send_report(store,draft["report_id"],"sender",lambda r:True)

def _postgres_store(tmp_path):
    database_url=os.getenv("WEEK6_TEST_DATABASE_URL") or os.getenv("WEEK6_DATABASE_URL")
    if not database_url: pytest.skip("Set WEEK6_TEST_DATABASE_URL to run PostgreSQL integration tests")
    return ApprovalStore(database_url=database_url,audit_path=tmp_path/"audit.jsonl")

def test_postgres_state_transitions_and_audit(tmp_path):
    store=_postgres_store(tmp_path)
    draft=store.create_draft("ALPHA",12,{"title":"Postgres report"},reviewer_id="pm-db-test")
    store.transition(draft["report_id"],"awaiting_review","workflow")
    with pytest.raises(PermissionError): store.transition(draft["report_id"],"approved","wrong-pm")
    approved=store.transition(draft["report_id"],"approved","pm-db-test")
    assert approved["state"]=="approved"
    assert [x["action"] for x in store.list_audit(draft["report_id"])][-1]=="transition:approved"

def test_ten_case_gate_at_least_90(tmp_path, monkeypatch):
    if not (os.getenv("WEEK6_TEST_DATABASE_URL") or os.getenv("WEEK6_DATABASE_URL")):
        pytest.skip("Set WEEK6_TEST_DATABASE_URL to run PostgreSQL evaluation")
    monkeypatch.chdir(Path(__file__).resolve().parents[1])
    result=run_evaluation(str(tmp_path/"evaluation.json"))
    assert result["total_cases"]==10 and result["success_rate"]>=.90
    assert result["gate_90_pass"] is True
    assert result["failure_injection"]["gate_all_pass"] is True
