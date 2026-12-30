"""LangGraph state and shared workflow dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TypedDict

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.llm.model import StructuredLLM
from app.services.progress import ProgressService
from app.tools.web_scraper import WebScraper
from app.tools.web_search import TavilySearchClient


class ResearchState(TypedDict, total=False):
    """Checkpointed workflow state. Every value is JSON-serializable."""

    research_id: str
    plan: dict[str, Any] | None
    approved_plan: bool
    approved_questions: list[dict[str, Any]] | None
    findings_approved: bool
    # Coverage loop bookkeeping (all JSON-serializable for checkpointing).
    additional_rounds: int
    additional_counts: dict[str, int]
    coverage_insufficient: list[str]
    needs_additional_research: bool
    error: str | None


@dataclass
class WorkflowDeps:
    """Runtime dependencies injected into the workflow graph.

    Tests inject deterministic fake LLM/search/scraper objects; production uses
    OpenRouter, Tavily and HTTPX through the same interfaces.
    """

    settings: Settings
    session_factory: async_sessionmaker[AsyncSession]
    progress: ProgressService
    llm: StructuredLLM
    search: TavilySearchClient
    scraper: WebScraper
