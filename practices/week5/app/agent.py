"""Agent orchestration: model chooses one of the three read-only tools."""
from agents import Agent, Runner
from app.config import OPENAI_MODEL, DEFAULT_ALLOWED_PROJECT
from app.tools import READ_ONLY_TOOLS
from app.access_context import set_request_context, reset_request_context
from app.usage import UsageTracker

INSTRUCTIONS = """
You are a read-only assistant for the supplied synthetic Mock Jira service.
Choose the most relevant tool from the three available tools:
- get_project_info
- get_sprint_issues
- get_issue_details

Never create, update, delete, assign, transition, or comment on Jira issues.
Use only tool results as evidence. Do not invent project names, issue keys, statuses,
assignees, due dates, sprint IDs, or counts.
If a tool returns HTTP 403, explain that the caller is not authorized for that project.
If a tool returns HTTP 404, explain that the project or issue was not found.
When answering about issues, include issue keys so the answer can be audited.
The X-Allowed-Project header is a teaching mock authorization mechanism, not production security.
"""

class MockJiraAgent:
    def __init__(self, model=OPENAI_MODEL, usage_tracker=None):
        self.model = model
        self.usage = usage_tracker or UsageTracker(model=model)
        self.agent = Agent(
            name="Week 5 Mock Jira Agent",
            instructions=INSTRUCTIONS,
            model=model,
            tools=READ_ONLY_TOOLS,
        )

    def run(self, request: str, allowed_project: str | None = None,
            scenario_id: str | None = None) -> str:
        effective_scope = allowed_project if allowed_project is not None else DEFAULT_ALLOWED_PROJECT
        # Check the budget before making a billable model request.
        self.usage.ensure_budget_available()
        tokens = set_request_context(effective_scope, scenario_id)
        try:
            result = Runner.run_sync(self.agent, request)
            responses = getattr(result, "raw_responses", None) or []
            if responses:
                for response in responses:
                    self.usage.record_success(response, operation="agent_run")
            else:
                # Keep a ledger entry but do not fabricate token counts.
                self.usage.record_success({}, operation="agent_run_usage_unavailable")
            return str(result.final_output)
        except Exception as exc:
            self.usage.record_failure(exc, operation="agent_run")
            raise
        finally:
            reset_request_context(tokens)
