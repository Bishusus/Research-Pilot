"""Report and section schemas."""

from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from app.schemas.common import CamelModel
from app.schemas.evidence import ReportEvaluationSchema


class ReportSectionSchema(CamelModel):
    id: str
    title: str
    content: list[str]
    bullets: list[str] | None = None


class ReportSchema(CamelModel):
    """Report shape expected by the frontend Report type."""

    id: str
    project_id: str
    title: str
    subtitle: str
    created_at: str
    updated_at: str
    saved: bool = False
    sections: list[ReportSectionSchema] = Field(default_factory=list)
    reference_ids: list[str] = Field(default_factory=list)
    word_count: int = 0
    reading_time_minutes: int = 1
    version: int = 1
    evaluation: ReportEvaluationSchema | None = None
    evaluation_history: list[ReportEvaluationSchema] = Field(default_factory=list)
    reference_summary: dict[str, Any] = Field(default_factory=dict)
    revision_count: int = 0


class ReportUpdateRequest(CamelModel):
    saved: bool | None = None
    title: str | None = Field(default=None, min_length=3, max_length=300)

    @field_validator("title", mode="before")
    @classmethod
    def _strip_title(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class SectionUpdateRequest(CamelModel):
    content: list[str] = Field(min_length=1)
    bullets: list[str] | None = None

    @field_validator("content")
    @classmethod
    def _clean_content(cls, value: list[str]) -> list[str]:
        cleaned = [" ".join(item.split()) for item in value if item and item.strip()]
        if not cleaned:
            raise ValueError("Section content cannot be empty.")
        return cleaned

    @field_validator("bullets")
    @classmethod
    def _clean_bullets(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned = [" ".join(item.split()) for item in value if item and item.strip()]
        return cleaned or None


class SectionDraft(CamelModel):
    paragraphs: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)


class ReportDraft(CamelModel):
    """Structured output for the writer LLM. Fixed fields guarantee all sections exist."""

    title: str = Field(min_length=5, max_length=300)
    subtitle: str = Field(min_length=10, max_length=500)
    executive_summary: SectionDraft
    introduction: SectionDraft
    research_objectives: SectionDraft
    methodology: SectionDraft
    findings: SectionDraft
    analysis: SectionDraft
    discussion: SectionDraft
    limitations: SectionDraft
    conclusion: SectionDraft
    recommendations: SectionDraft
    future_research: SectionDraft


class ReportRegenerationDraft(SectionDraft):
    """Structured output for regenerating one report section."""
