"""Week 6 orchestration: RAG -> direct Week 5 sprint-issues tool -> report -> approval."""
import json
from pathlib import Path
from datetime import datetime, timezone
from app.rag_client import RAGClient
from app.jira_client import MockJiraClient
from app.access_context import set_request_context, reset_request_context
from app.report_generation import WeeklyReportGenerator
from app.weekly_report import (build_weekly_report, extract_sprint_issues,
                               validate_jira_tool_results, validate_narrative)
from app.approval_store import ApprovalStore
from app.week6_config import WEEK6_TRACE_PATH, WEEK6_REPORT_DIR

class WorkflowError(RuntimeError):
    pass

class WeeklyReportWorkflow:
    def __init__(self, rag_client=None, jira_client=None, store=None,
                 report_generator=None, trace_path=WEEK6_TRACE_PATH,
                 report_dir=WEEK6_REPORT_DIR):
        self.rag = rag_client or RAGClient()
        self.jira = jira_client or MockJiraClient()
        self.report_generator = report_generator or WeeklyReportGenerator()
        self.store = store or ApprovalStore()
        self.trace_path, self.report_dir = Path(trace_path), Path(report_dir)

    def _trace(self, run_id, step, status, details=None):
        self.trace_path.parent.mkdir(parents=True, exist_ok=True)
        row = {"timestamp": datetime.now(timezone.utc).isoformat(), "run_id": run_id,
               "step": step, "status": status, "details": details or {}}
        with self.trace_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")

    def run(self, project_key: str, sprint_id: int, reviewer_id: str, top_k: int = 5):
        project_key = (project_key or "").strip().upper()
        reviewer_id = (reviewer_id or "").strip()
        if not project_key or not reviewer_id:
            raise ValueError("project_key and reviewer_id are required")
        if sprint_id < 1:
            raise ValueError("sprint_id must be positive")
        run_id = f"{project_key}-{sprint_id}-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}"
        persisted_report_id = None
        try:
            # Step 1: Week 4 RAG API enforces project scope before retrieval/generation.
            question = (f"For project {project_key}, provide documented goals, milestones, "
                        "acceptance criteria, dependencies, risks and upcoming work relevant "
                        "to the weekly delivery report. Cite every factual statement.")
            rag_result = self.rag.ask(project_key, question, top_k=top_k)
            rag_result = self._validate_rag_result(
                            rag_result,
                            project_key
                )
            self._trace(run_id, "week4_rag_retrieval_and_answer", "success", {
                "rag_status": rag_result.get("status"),
                "citation_count": len(rag_result.get("citations") or [])})

            # Step 2: Call only Week 5's deterministic read-only get_sprint_issues client method.
            context_token = set_request_context(project_key, run_id)
            try:
                jira_response = self.jira.get_sprint_issues(project_key, sprint_id)
            finally:
                reset_request_context(context_token)
            tool_results = [{
                "tool_name": "get_sprint_issues",
                "parameters": {"project_key": project_key, "sprint_id": sprint_id},
                "result": jira_response,
            }]
            validate_jira_tool_results(tool_results, project_key)
            issues = extract_sprint_issues(tool_results, project_key, sprint_id)
            self._trace(run_id, "week5_get_sprint_issues", "success", {
                "tool": "get_sprint_issues", "issue_count": len(issues),
                "issue_keys": [x.get("issue_key") for x in issues]})

            # Step 3: Python derives auditable facts; the LLM only writes narrative fields.
            report = build_weekly_report(project_key, sprint_id, issues, rag_result)
            report["sources"]["jira"]["tools_used"] = ["get_sprint_issues"]
            narrative_input = {
                "project_key": project_key, "sprint_id": sprint_id,
                "progress": report["progress"], "completed_work": report["completed_work"],
                "blockers": report["blockers"], "risks": report["risks"],
                "next_steps": report["next_steps"], "rag_answer": report["project_context"],
                "rag_citations": report["sources"]["rag"],
                "jira_analysis": "", "uncertain_facts": report["uncertain_facts"],
            }
            narrative = self.report_generator.generate(narrative_input)
            report["narrative"] = validate_narrative(narrative, report)
            report["uncertain_facts"] = list(dict.fromkeys(
                report["uncertain_facts"] + report["narrative"].get("uncertain_facts", [])))
            self._trace(run_id, "week6_llm_report_drafting", "success", {
                "narrative_fields": sorted(report["narrative"].keys())})

            # Step 4: Persist complete report in PostgreSQL, then move to awaiting_review.
            saved = self.store.create_draft(project_key, sprint_id, report,
                                            reviewer_id=reviewer_id, actor_id="week6_workflow")
            persisted_report_id = saved["report_id"]
            saved = self.store.transition(saved["report_id"], "awaiting_review",
                                          actor_id="week6_workflow")
            self.report_dir.mkdir(parents=True, exist_ok=True)
            (self.report_dir / f"{saved['report_id']}.json").write_text(
                json.dumps(saved, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            (self.report_dir / f"{saved['report_id']}.md").write_text(
                self.render_report_markdown(saved), encoding="utf-8")
            self._trace(run_id, "persist_and_submit_for_review", "success", {
                "report_id": saved["report_id"], "state": saved["state"]})
            return {"ok": True, "run_id": run_id, "report_id": saved["report_id"],
                    "state": saved["state"], "report": saved["report"],
                    "jira_tools_used": ["get_sprint_issues"]}
        except Exception as exc:
            self._trace(run_id, "workflow_aborted", "safe_stop", {
                "error_type": type(exc).__name__, "message": str(exc)[:300],
                "partial_report_created": persisted_report_id is not None,
                "report_id": persisted_report_id})
            return {"ok": False, "run_id": run_id, "state": "stopped",
                    "error_type": type(exc).__name__, "error": str(exc),
                    "report_id": persisted_report_id}
    @staticmethod
    def render_report_markdown(saved: dict) -> str:
        report = saved["report"]
        narrative = report.get("narrative", {})
        lines = [f"# {report['title']}", "", f"- Report ID: `{saved['report_id']}`",
                f"- State: `{saved['state']}`", f"- Reviewer: `{saved.get('reviewer_id') or 'Not assigned'}`", ""]
        for heading, key in [("Executive summary", "executive_summary"),
                            ("Progress summary", "progress_summary"),
                            ("Blocker summary", "blocker_summary"),
                         ("Risk summary", "risk_summary"),
                         ("Next steps summary", "next_steps_summary")]:
            lines += [f"## {heading}", "", narrative.get(key, "Not provided."), ""]
        lines += ["## Progress metrics", "", f"- Total issues: {report['progress']['total_issues']}",
            f"- Completed: {report['progress']['completed']}",
            f"- Completion rate: {report['progress']['completion_rate']}",
            f"- Status breakdown: `{json.dumps(report['progress']['status_breakdown'], ensure_ascii=False)}`", "",
            "## Completed work", ""]
        lines += [f"- **{x['issue_key']}** — {x.get('summary')} ({x.get('status')}) — {x['source']}" for x in report["completed_work"]] or ["- No completed issue evidenced."]
        lines += ["", "## Blockers", ""]
        lines += [f"- **{x['issue_key']}** — {x.get('summary')}; {x.get('blocker')} — {x['source']}" for x in report["blockers"]] or ["- No blocker evidenced."]
        lines += ["", "## Risks", ""]
        lines += [f"- **{x['issue_key']}** ({x.get('priority')}) — {x.get('reason')} — {x['source']}" for x in report["risks"]] or ["- No Jira risk fact identified from returned sprint issues."]
        lines += ["", "## Next steps", ""]
        lines += [f"- **{x['issue_key']}** — {x.get('summary')}; owner: {x.get('assignee') or 'Unknown'}; due: {x.get('due_date') or 'Unknown'} — {x['source']}" for x in report["next_steps"]] or ["- No next-step issue identified."]
        lines += ["", "## RAG project context", "", report["project_context"].get("answer") or "No supported project context retrieved.", "", "## Sources", ""]
        lines += [f"- Jira tools: {', '.join(report['sources']['jira'].get('tools_used', []))}"]
        lines += [f"- Jira: project `{report['sources']['jira']['project_key']}`, sprint `{report['sources']['jira']['sprint_id']}`"]
        lines += [f"- RAG citations: {len(report['sources']['rag'])}"]

        return "\n".join(lines) + "\n"

    def _validate_rag_result(self, rag_result, project_key):
        if not isinstance(rag_result, dict):
            raise WorkflowError("Invalid RAG response")

        status = rag_result.get("status")

        if status in ("unauthorized", "failed", "error"):
            raise WorkflowError(f"RAG request failed: {status}")

        if status not in ("answered", "insufficient_evidence", "conflict"):
            raise WorkflowError(f"Unsupported RAG status: {status}")

        citations = rag_result.get("citations") or []

        if not isinstance(citations, list):
            raise WorkflowError("Invalid RAG citations")

        for citation in citations:
            citation_project = citation.get("project_id")

        if citation_project != project_key:
            raise WorkflowError(
                f"Cross-project RAG citation detected: {citation_project}"
            )

        if status == "answered" and not citations:
            raise WorkflowError(
            "RAG returned answered status without citations"
        )

        return rag_result
