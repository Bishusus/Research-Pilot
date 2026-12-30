"""Research API request and response schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, field_validator

from app.schemas.common import CamelModel
from app.schemas.planning import ApprovePlanRequest, ResearchConfigSchema, ResearchPlanSchema, ResearchQuestionSchema
from app.schemas.source import FindingsResponse, ResearchResultSchema, SourceSchema


class ResearchMetricsSchema(CamelModel):
    sources_discovered: int = 0
    sources_accepted: int = 0
    questions_total: int = 0
    questions_answered: int = 0
    evidence_collected: int = 0
    hours_saved: float = 0
    duration_seconds: float = 0


class ActivityItemSchema(CamelModel):
    id: str
    type: Literal["search", "source", "question", "evidence", "analysis", "system"]
    title: str
    detail: str
    timestamp: str


class ResearchResponse(CamelModel):
    """Complete research project in the shape the frontend consumes."""

    id: str
    title: str
    config: ResearchConfigSchema
    plan: ResearchPlanSchema
    status: Literal["in_progress", "awaiting_review", "completed", "cancelled", "failed"]
    workflow_status: str
    progress: float = 0
    current_stage: str | None = None
    created_at: str
    updated_at: str
    completed_at: str | None = None
    duration_seconds: float | None = None
    questions: list[ResearchQuestionSchema] = Field(default_factory=list)
    sources: list[SourceSchema] = Field(default_factory=list)
    metrics: ResearchMetricsSchema
    result: ResearchResultSchema | None = None
    report_id: str | None = None
    findings_approved: bool = False
    activities: list[ActivityItemSchema] = Field(default_factory=list)
    error: str | None = None
    follow_up_notes: list[dict[str, Any]] = Field(default_factory=list)


class PlanResponse(ResearchPlanSchema):
    """GET /research/{id}/plan returns the plan plus its research id."""


class ApproveFindingsRequest(CamelModel):
    approved: bool = True


class FollowUpRequest(CamelModel):
    note: str = Field(min_length=8, max_length=500)

    @field_validator("note", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class FollowUpResponse(CamelModel):
    queued: bool = True
    note: str


class CancelResponse(CamelModel):
    cancelled: bool = True
    research: ResearchResponse


class ApprovePlanBody(ApprovePlanRequest):
    """Alias used by routers."""


__all__ = [
    "ActivityItemSchema",
    "ApproveFindingsRequest",
    "ApprovePlanBody",
    "CancelResponse",
    "FindingsResponse",
    "FollowUpRequest",
    "FollowUpResponse",
    "PlanResponse",
    "ResearchConfigSchema",
    "ResearchMetricsSchema",
    "ResearchResponse",
    "ResearchResultSchema",
]
