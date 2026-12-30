"""Shared FastAPI dependencies."""

from __future__ import annotations

from fastapi import Request

from app.core.config import Settings
from app.services.analytics_service import AnalyticsService
from app.services.research_service import ResearchService
from app.services.report_service import ReportService


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_research_service(request: Request) -> ResearchService:
    return request.app.state.research_service


def get_report_service(request: Request) -> ReportService:
    return request.app.state.report_service


def get_analytics_service(request: Request) -> AnalyticsService:
    return request.app.state.analytics_service
