"""Week 6 orchestration: RAG -> direct Week 5 sprint tool -> report -> approval."""
import json
from datetime import datetime, timezone
from pathlib import Path

from app.rag_client import RAGClient
from app.jira_client import MockJiraClient
from app.access_context import set_request_context, reset_request_context
from app.report_generation import WeeklyReportGenerator
from app.weekly_report import (
    build_weekly_report,
    extract_sprint_issues,
    validate_jira_tool_results,
    validate_narrative,
    validate_report_sources,
)
from app.approval_store import ApprovalStore
from app.security import redact
from app.week6_config import WEEK7_TRACE_PATH, WEEK7_REPORT_DIR


class WorkflowError(RuntimeError):
    pass


class WeeklyReportWorkflow:
    def __init__(
        self,
        rag_client=None,
        jira_client=None,
        store=None,
        report_generator=None,
        trace_path=WEEK7_TRACE_PATH,
        report_dir=WEEK7_REPORT_DIR,
    ):
        self.rag = rag_client or RAGClient()
        self.jira = jira_client or MockJiraClient()
        self.report_generator = report_generator or WeeklyReportGenerator()
        self.store = store or ApprovalStore()
        self.trace_path = Path(trace_path)
        self.report_dir = Path(report_dir)

    def _trace(self, run_id, step, status, details=None):
        self.trace_path.parent.mkdir(parents=True, exist_ok=True)
        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "run_id": run_id,
            "step": step,
            "status": status,
            "details": redact(details or {}),
        }
        with self.trace_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    def _validate_rag_result(self, rag_result, project_key):
        if not isinstance(rag_result, dict):
            raise WorkflowError("Invalid RAG response")

        status = rag_result.get("status")
        allowed = {"answered", "insufficient_evidence", "conflict"}
        if status in {"unauthorized", "failed", "error"}:
            raise WorkflowError(f"RAG request failed: {status}")
        if status not in allowed:
            raise WorkflowError(f"Unsupported RAG status: {status}")

        citations = rag_result.get("citations") or []
        if not isinstance(citations, list):
            raise WorkflowError("Invalid RAG citations")

        for citation in citations:
            if not isinstance(citation, dict):
                raise WorkflowError("Invalid RAG citation entry")
            citation_project = str(citation.get("project_id") or "").strip().upper()
            if citation_project != project_key:
                raise WorkflowError(
                    f"Cross-project RAG citation detected: {citation_project}"
                )
            if not citation.get("evidence_id") or not citation.get("document_id"):
                raise WorkflowError(
                    "RAG citation is missing evidence_id or document_id"
                )
        if status == "answered":
            if not citations:
                raise WorkflowError(
                    "RAG returned answered status without citations"
                )
            if not str(rag_result.get("answer") or "").strip():
                raise WorkflowError("RAG returned answered status without answer text")

        return rag_result

    def _build_narrative_input(self, report):
        return {
            "project_key": report["project_key"],
            "sprint_id": report["sprint_id"],
            "progress": report["progress"],
            "completed_work": report["completed_work"],
            "blockers": report["blockers"],
            "risks": report["risks"],
            "next_steps": report["next_steps"],
            "rag_answer": report["project_context"],
            "rag_citations": report["sources"]["rag"],
            "jira_analysis": report.get("jira_analysis", ""),
            "uncertain_facts": report["uncertain_facts"],
        }

    def run(self, project_key: str, sprint_id: int, reviewer_id: str, top_k: int = 5):
        project_key = (project_key or "").strip().upper()
        reviewer_id = (reviewer_id or "").strip()

        if not project_key or not reviewer_id:
            raise ValueError("project_key and reviewer_id are required")
        if sprint_id < 1:
            raise ValueError("sprint_id must be positive")
        if top_k < 1:
            raise ValueError("top_k must be positive")

        run_id = (
            f"{project_key}-{sprint_id}-"
            f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}"
        )
        persisted_report_id = None

        try:
            # Step 1: Week 4 RAG retrieval and answer.
            question = (
                f"For project {project_key}, provide documented goals, milestones, "
                "acceptance criteria, dependencies, risks and upcoming work relevant "
                "to the weekly delivery report. Cite every factual statement."
            )
            rag_result = self._validate_rag_result(
                self.rag.ask(project_key, question, top_k=top_k),
                project_key,
            )
            self._trace(
                run_id,
                "week4_rag_retrieval_and_answer",
                "success",
                {
                    "rag_status": rag_result.get("status"),
                    "citation_count": len(rag_result.get("citations") or []),
                },
            )

            # Step 2: Call the direct, read-only Week 5 sprint-issues method.
            context_token = set_request_context(project_key, run_id)
            try:
                jira_response = self.jira.get_sprint_issues(
                    project_key, sprint_id
                )
            finally:
                reset_request_context(context_token)

            tool_results = [{
                "tool_name": "get_sprint_issues",
                "parameters": {
                    "project_key": project_key,
                    "sprint_id": sprint_id,
                },
                "result": jira_response,
            }]
            validate_jira_tool_results(tool_results, project_key)
            issues = extract_sprint_issues(
                tool_results, project_key, sprint_id
            )
            self._trace(
                run_id,
                "week5_get_sprint_issues",
                "success",
                {
                    "tool": "get_sprint_issues",
                    "issue_count": len(issues),
                    "issue_keys": [x.get("issue_key") for x in issues],
                },
            )

            # Step 3: Python derives facts and maps each issue/evidence source.
            report = build_weekly_report(
                project_key, sprint_id, issues, rag_result
            )
            validate_report_sources(report)

            # Step 4: LLM receives validated facts and returns narrative only.
            narrative_input = self._build_narrative_input(report)
            narrative = self.report_generator.generate(narrative_input)
            report["narrative"] = validate_narrative(narrative, report)

            # Keep Python uncertainty authoritative. LLM questions are separate.
            report["llm_review_questions"] = list(dict.fromkeys(
                report["narrative"].get("uncertain_facts", [])
            ))
            self._trace(
                run_id,
                "week6_llm_report_drafting",
                "success",
                {"narrative_fields": sorted(report["narrative"].keys())},
            )

            # Step 5: Persist report and transition to awaiting_review.
            saved = self.store.create_draft(
                project_key,
                sprint_id,
                report,
                reviewer_id=reviewer_id,
                actor_id="week6_workflow",
            )
            persisted_report_id = saved["report_id"]
            saved = self.store.transition(
                saved["report_id"],
                "awaiting_review",
                actor_id="week6_workflow",
            )

            # PostgreSQL is authoritative. File artifacts are secondary;
            # their failure must not turn an already-persisted report into a
            # failed generation that a user might retry and duplicate.
            try:
                self.report_dir.mkdir(parents=True, exist_ok=True)
                (self.report_dir / f"{saved['report_id']}.json").write_text(
                    json.dumps(saved, ensure_ascii=False, indent=2, default=str),
                    encoding="utf-8",
                )
                (self.report_dir / f"{saved['report_id']}.md").write_text(
                    self.render_report_markdown(saved),
                    encoding="utf-8",
                )
            except Exception as artifact_error:
                self._trace(
                    run_id,
                    "write_report_artifacts",
                    "warning",
                    {
                        "report_id": saved["report_id"],
                        "error_type": type(artifact_error).__name__,
                        "message": str(artifact_error)[:300],
                    },
                )

            self._trace(
                run_id,
                "persist_and_submit_for_review",
                "success",
                {
                    "report_id": saved["report_id"],
                    "state": saved["state"],
                },
            )
            return {
                "ok": True,
                "run_id": run_id,
                "report_id": saved["report_id"],
                "state": saved["state"],
                "report": saved["report"],
                "jira_tools_used": ["get_sprint_issues"],
            }

        except Exception as exc:
            self._trace(
                run_id,
                "workflow_aborted",
                "safe_stop",
                {
                    "error_type": type(exc).__name__,
                    "message": str(exc)[:300],
                    "partial_report_created": persisted_report_id is not None,
                    "report_id": persisted_report_id,
                },
            )
            return {
                "ok": False,
                "run_id": run_id,
                "state": "stopped",
                "error_type": type(exc).__name__,
                "error": str(exc),
                "report_id": persisted_report_id,
            }

    @staticmethod
    def _format_jira_source(source):
        if not isinstance(source, dict):
            return "Source unavailable"
        return (
            f"Jira `{source.get('issue_key', 'Unknown')}` "
            f"(project: `{source.get('project_id', 'Unknown')}`, "
            f"sprint: `{source.get('sprint_id', 'Unknown')}`)"
        )

    @staticmethod
    def _format_rag_sources(sources):
        lines = []
        for source in sources or []:
            lines.append(
                f"- **{source.get('document_id', 'Unknown document')}** "
                f"— {source.get('title') or 'Untitled'} "
                f"(evidence: `{source.get('evidence_id', 'Unknown')}`, "
                f"chunk: `{source.get('chunk_index', 'Unknown')}`, "
                f"lines: {source.get('start_line', '?')}–"
                f"{source.get('end_line', '?')})"
            )
            quote = source.get("supporting_quote")
            if quote:
                lines.append(f'  - Supporting quote: "{quote}"')
            path = source.get("source_path")
            if path:
                lines.append(f"  - Source path: `{path}`")
        return lines or ["- No RAG source available."]

    @classmethod
    def render_report_markdown(cls, saved: dict) -> str:
        report = saved["report"]
        narrative = report.get("narrative", {})
        lines = [
            f"# {report['title']}",
            "",
            f"- Report ID: `{saved['report_id']}`",
            f"- State: `{saved['state']}`",
            f"- Reviewer: `{saved.get('reviewer_id') or 'Not assigned'}`",
            "",
        ]

        for heading, key in [
            ("Executive summary", "executive_summary"),
            ("Progress summary", "progress_summary"),
            ("Blocker summary", "blocker_summary"),
            ("Risk summary", "risk_summary"),
            ("Next steps summary", "next_steps_summary"),
        ]:
            lines.extend([
                f"## {heading}",
                "",
                narrative.get(key, "Not provided."),
                "",
            ])

        progress = report["progress"]
        lines.extend([
            "## Progress metrics",
            "",
            f"- Total issues: {progress['total_issues']}",
            f"- Completed: {progress['completed']}",
            f"- Completion rate: {progress['completion_rate']}",
            f"- Status breakdown: `{json.dumps(progress['status_breakdown'], ensure_ascii=False)}`",
            "",
        ])

        for section, heading, empty_text in [
            ("completed_work", "Completed work", "No completed issue evidenced."),
            ("blockers", "Blockers", "No blocker evidenced."),
            ("risks", "Risks", "No Jira risk fact identified from returned sprint issues."),
            ("next_steps", "Next steps", "No next-step issue identified."),
        ]:
            lines.extend([f"## {heading}", ""])
            items = report.get(section, [])
            if not items:
                lines.append(f"- {empty_text}")
                lines.append("")
                continue
            for item in items:
                key = item.get("issue_key", "Unknown issue")
                summary = item.get("summary") or ""
                source = cls._format_jira_source(item.get("source"))
                if section == "completed_work":
                    detail = f"({item.get('status')})"
                elif section == "blockers":
                    detail = item.get("blocker") or item.get("status") or ""
                elif section == "risks":
                    detail = item.get("reason") or ""
                else:
                    detail = (
                        f"owner: {item.get('assignee') or 'Unknown'}; "
                        f"due: {item.get('due_date') or 'Unknown'}"
                    )
                lines.append(f"- **{key}** — {summary}; {detail} — {source}")
            lines.append("")

        context = report.get("project_context", {})
        lines.extend([
            "## RAG project context",
            "",
            context.get("answer") or "No supported project context retrieved.",
            "",
            "## Auditable facts",
            "",
        ])
        facts = context.get("facts", [])
        if not facts:
            lines.extend(["- No supported RAG facts were produced.", ""])
        for fact in facts:
            lines.extend([
                f"### {fact.get('fact_id', 'Unknown fact')}",
                "",
                f"- **Fact:** {fact.get('content', '')}",
                f"- **Status:** {fact.get('status', 'uncertain')}",
                f"- **Project:** `{fact.get('project_id', 'Unknown')}`",
                "",
                "**Evidence:**",
            ])
            lines.extend(cls._format_rag_sources(fact.get("sources", [])))
            lines.append("")

        lines.extend(["## Python-derived uncertain facts", ""])
        uncertain = report.get("uncertain_facts", [])
        lines.extend([f"- {x}" for x in uncertain] or ["- None recorded."])
        lines.extend(["", "## LLM review questions", ""])
        questions = report.get("llm_review_questions", [])
        lines.extend([f"- {x}" for x in questions] or ["- None recorded."])

        lines.extend(["", "## Sources", ""])
        jira = report["sources"]["jira"]
        lines.extend([
            f"- Jira tool: {', '.join(jira.get('tools_used', []))}",
            f"- Jira project: `{jira['project_key']}`",
            f"- Sprint: `{jira['sprint_id']}`",
            "",
            "### RAG documents",
        ])
        lines.extend(cls._format_rag_sources(report["sources"]["rag"]))
        return "\n".join(lines) + "\n"
