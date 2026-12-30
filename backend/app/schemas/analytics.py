"""Analytics response schemas (match the frontend chart data shapes)."""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import CamelModel


class ActivityPointSchema(CamelModel):
    month: str
    projects: int = 0
    reports: int = 0


class SourcePointSchema(CamelModel):
    month: str
    sources: int = 0


class CategoryPointSchema(CamelModel):
    name: str
    value: int
    color: str


class CompletionPointSchema(CamelModel):
    type: str
    minutes: float


class AnalyticsSummarySchema(CamelModel):
    average_minutes: float = 0
    average_change: float = 0
    reports_this_month: int = 0
    reports_change: float = 0
    sources_this_month: int = 0
    sources_change: float = 0
    hours_saved: float = 0
    hours_saved_change: float = 0


class AnalyticsResponse(CamelModel):
    activity: list[ActivityPointSchema] = Field(default_factory=list)
    sources: list[SourcePointSchema] = Field(default_factory=list)
    categories: list[CategoryPointSchema] = Field(default_factory=list)
    completion: list[CompletionPointSchema] = Field(default_factory=list)
    summary: AnalyticsSummarySchema = Field(default_factory=AnalyticsSummarySchema)
