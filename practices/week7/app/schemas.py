"""Phase 2: strict request schemas."""
import re
from pydantic import BaseModel, ConfigDict, Field, field_validator

PROJECT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,19}$")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ReportRunRequest(StrictModel):
    project_key: str = Field(min_length=1, max_length=20)
    sprint_id: int = Field(ge=1, le=2_147_483_647)
    top_k: int = Field(default=5, ge=1, le=20)

    @field_validator("project_key")
    @classmethod
    def validate_project(cls, value: str) -> str:
        if not PROJECT_RE.fullmatch(value):
            raise ValueError("Invalid project key")
        return value.upper()


class ApprovalRequest(StrictModel):
    decision: str

    @field_validator("decision")
    @classmethod
    def validate_decision(cls, value: str) -> str:
        if value not in {"approved", "rejected"}:
            raise ValueError("Decision must be approved or rejected")
        return value


class SendRequest(StrictModel):
    report_id: str = Field(min_length=1, max_length=128)
    destination: str = Field(min_length=1, max_length=254)
