"""Per-request authorization context for the training mock.

The mock service expects X-Allowed-Project to equal the requested project.
This context is only a local teaching simulation, not production identity.
"""
from contextvars import ContextVar

_allowed_project: ContextVar[str | None] = ContextVar("allowed_project", default=None)
_scenario_id: ContextVar[str | None] = ContextVar("scenario_id", default=None)

def set_request_context(allowed_project: str | None, scenario_id: str | None = None):
    project_token = _allowed_project.set(allowed_project.upper() if allowed_project else None)
    scenario_token = _scenario_id.set(scenario_id)
    return project_token, scenario_token

def reset_request_context(tokens):
    project_token, scenario_token = tokens
    _allowed_project.reset(project_token)
    _scenario_id.reset(scenario_token)

def get_allowed_project() -> str | None:
    return _allowed_project.get()

def get_scenario_id() -> str | None:
    return _scenario_id.get()
