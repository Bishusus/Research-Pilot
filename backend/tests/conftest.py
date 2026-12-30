"""Shared deterministic fixtures: fake LLM, fake search and fake scraper.

Tests never call OpenRouter or Tavily. The full workflow runs against SQLite
with LangGraph's in-memory checkpointer and the same production graph code.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel

from app.core.config import Settings
from app.core.errors import SearchError
from app.main import create_app
from app.schemas.planning import PlanDraft, QuestionDraft, ResearchAreaSchema
from app.schemas.evidence import EvidenceExtractionBatch, EvidenceItemDraft, ReportEvaluationDraft
from app.schemas.report import ReportDraft, ReportRegenerationDraft, SectionDraft
from app.schemas.source import (
    ContradictionSchema,
    KeyDiscoverySchema,
    LLMSourceJudgement,
    QuestionFindingSchema,
    ResearchGapSchema,
    SourceEvaluationBatch,
    StatisticHighlightSchema,
    SynthesisDraft,
)
from app.tools.web_search import SearchResult


def _fake_section(label: str, extra: list[str] | None = None, *, target_words: int = 115) -> SectionDraft:
    """Build a unique, long-enough report section for deterministic quality-gate tests."""
    paragraphs = list(extra or [])
    paragraphs.append(
        f"The {label} shows that agentic AI can improve engineering throughput when teams set clear task boundaries and review generated code [[1]]."
    )
    index = 1
    while sum(len(item.split()) for item in paragraphs) < target_words:
        paragraphs.append(
            f"Evidence detail {index} in the {label} links workflow adaptation and clear ownership to reliable delivery outcomes under human review [[1]]."
        )
        index += 1
    return SectionDraft(paragraphs=paragraphs)


class FakeLLM:
    """Deterministic structured-output fake keyed by the requested Pydantic schema."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.fail_on: set[str] = set()
        self.low_quality = False
        self.report_number: str | None = None
        self.omit_evidence_question: str | None = None

    async def structured(self, schema: type[BaseModel], *, system: str, user: str) -> Any:
        name = schema.__name__
        self.calls.append(name)
        if name in self.fail_on:
            raise RuntimeError(f"simulated LLM failure in {name}")

        if schema is PlanDraft:
            return PlanDraft(
                objective_summary=(
                    "Assess how agentic AI changes software engineering team productivity, quality and "
                    "workflow design, so leadership can prioritize adoption investments with clear evidence."
                ),
                questions=[
                    QuestionDraft(text="How does agentic AI affect software engineering team productivity?", rationale="Measures the core productivity claim."),
                    QuestionDraft(text="What quality and reliability risks appear when teams adopt agentic coding tools?", rationale="Balances productivity with quality outcomes."),
                    QuestionDraft(text="Which adoption practices help engineering teams integrate agentic AI safely?", rationale="Identifies actionable practices."),
                ],
                methodology=[
                    "Generate targeted questions from the research brief.",
                    "Search public web sources and extract readable evidence.",
                    "Screen sources for relevance, recency and credibility signals.",
                    "Synthesize evidence with explicit citations and validation.",
                ],
                research_areas=[
                    ResearchAreaSchema(title="Productivity effects", description="Evidence on throughput, cycle time and developer experience."),
                    ResearchAreaSchema(title="Quality and risk", description="Evidence on defects, review burden and security concerns."),
                ],
            )

        if schema is SourceEvaluationBatch:
            source_ids = re.findall(r"--- SOURCE ID: ([^\s-]+) ---", user)
            return SourceEvaluationBatch(
                evaluations=[
                    LLMSourceJudgement(
                        source_id=source_id,
                        relevance_score=90,
                        credibility_level="high",
                        credibility_notes="Specific reporting with a named author and clear sourcing.",
                    )
                    for source_id in dict.fromkeys(source_ids)
                ]
            )

        if schema is EvidenceExtractionBatch:
            items: list[EvidenceItemDraft] = []
            blocks = user.split("--- SOURCE ID: ")
            for block in blocks[1:]:
                source_id = block.split(" ---", 1)[0].strip()
                qid_match = re.search(r"Research question ID: (q[_a-zA-Z0-9]+)", block)
                if source_id and qid_match:
                    question_id = qid_match.group(1)
                    if self.omit_evidence_question and self.omit_evidence_question in question_id:
                        continue
                    items.append(
                        EvidenceItemDraft(
                            source_id=source_id,
                            research_question_id=question_id,
                            claim="A reviewed field study reports a 42 percent improvement in release velocity.",
                            supporting_text=(
                                "A field study reports 42 percent improvement in release velocity, while practitioners "
                                "emphasize code review discipline, clear ownership and guardrails for generated code."
                            ),
                            evidence_type="statistical",
                            numerical_value="42 percent",
                            unit="percent",
                            population_or_sample="Reviewed engineering teams",
                            limitations="Short-term evidence base.",
                            confidence="medium",
                        )
                    )
                    items.append(
                        EvidenceItemDraft(
                            source_id=source_id,
                            research_question_id=question_id,
                            claim="Outcomes are uneven when teams adopt agentic coding tools without workflow adaptation.",
                            supporting_text=(
                                "Teams that adopt agentic coding tools without workflow adaptation see uneven quality outcomes."
                            ),
                            evidence_type="research_conclusion",
                            limitations="Based on the reviewed sources only.",
                            confidence="medium",
                        )
                    )
            return EvidenceExtractionBatch(items=items)

        if schema is ReportEvaluationDraft:
            if self.low_quality:
                return ReportEvaluationDraft(
                    relevance_score=30,
                    coverage_score=30,
                    evidence_score=30,
                    citation_score=30,
                    analytical_depth_score=20,
                    consistency_score=30,
                    writing_quality_score=20,
                    statistical_reliability_score=30,
                    completeness_score=40,
                    identified_issues=["The report repeats generic statements and needs stronger analysis."],
                    improvement_suggestions=["Make each section distinct and tie findings to evidence."],
                )
            return ReportEvaluationDraft(
                relevance_score=92,
                coverage_score=90,
                evidence_score=88,
                citation_score=95,
                analytical_depth_score=86,
                consistency_score=90,
                writing_quality_score=88,
                statistical_reliability_score=92,
                completeness_score=94,
                identified_issues=[],
                improvement_suggestions=["Add more recent regional data if available."],
            )

        if schema is SynthesisDraft:
            question_ids = re.findall(r"^- \[([^\]]+)\] ", user, re.M)
            source_ids = list(dict.fromkeys(re.findall(r"--- SOURCE ID: ([^\s-]+) ---", user)))
            primary = source_ids[0]
            secondary = source_ids[1] if len(source_ids) > 1 else primary
            return SynthesisDraft(
                executive_summary=(
                    "The reviewed evidence indicates that agentic AI can improve engineering throughput when teams "
                    "pair adoption with code review discipline and clear task boundaries. Effects on quality are "
                    "mixed and depend on how tools are integrated into existing workflows."
                ),
                question_findings=[
                    QuestionFindingSchema(
                        question_id=question_id,
                        findings="Evidence from the reviewed sources shows a reported improvement alongside adoption caveats.",
                        answered=True,
                        supporting_source_ids=[primary],
                        confidence="medium",
                    )
                    for question_id in question_ids
                ],
                key_discoveries=[
                    KeyDiscoverySchema(
                        title="Throughput gains require workflow adaptation",
                        description="Reported gains appear when agentic tools are embedded in scoped tasks with human review.",
                        source_ids=[primary],
                        confidence="medium",
                    ),
                    KeyDiscoverySchema(
                        title="Quality outcomes depend on review discipline",
                        description="Sources connect reliable outcomes to strong review practices and clear ownership.",
                        source_ids=[primary, secondary],
                        confidence="medium",
                    ),
                ],
                statistics=[
                    StatisticHighlightSchema(
                        label="Reported improvement",
                        value="42 percent",
                        description="One reviewed source reports a 42 percent improvement in release velocity.",
                        source_ids=[primary],
                    )
                ],
                contradictions=[],
                gaps=[
                    ResearchGapSchema(
                        title="Limited long-term evidence",
                        description="Few reviewed sources track outcomes beyond a single adoption cycle.",
                        opportunity="Run a longitudinal study across multiple teams.",
                    ),
                    ResearchGapSchema(
                        title="Limited small-team evidence",
                        description="Evidence about very small engineering teams is sparse.",
                        opportunity="Compare outcomes by team size in a follow-up review.",
                    ),
                ],
            )

        if schema is ReportDraft:
            findings_extra = None
            if self.report_number:
                findings_extra = [f"The review found that {self.report_number} of teams improved [[1]]."]
            return ReportDraft(
                title="Agentic AI in Software Engineering Teams",
                subtitle="Evidence review of productivity, quality and adoption practices",
                executive_summary=_fake_section("executive summary", ["The reviewed evidence links agentic AI adoption to throughput and quality when paired with human review [[1]]."], target_words=130),
                introduction=_fake_section("introduction"),
                research_objectives=_fake_section(
                    "research objectives",
                    ["The review answers three questions about productivity, quality and adoption practices [[1]]."],
                ),
                methodology=_fake_section("methodology"),
                findings=_fake_section("findings", findings_extra),
                analysis=_fake_section("analysis"),
                discussion=_fake_section("discussion"),
                limitations=_fake_section("limitations"),
                conclusion=_fake_section("conclusion"),
                recommendations=_fake_section("recommendations"),
                future_research=_fake_section("future research"),
            )

        if schema is ReportRegenerationDraft:
            return ReportRegenerationDraft(
                paragraphs=["This rewritten section synthesizes the reviewed evidence with stronger focus on adoption conditions [[1]]."],
                bullets=["Rewritten takeaway grounded in accepted sources [[1]]."],
            )

        raise AssertionError(f"FakeLLM received an unexpected schema: {name}")


class FakeSearch:
    """Deterministic Tavily replacement with deduplication-friendly results."""

    def __init__(self, *, delay: float = 0.0) -> None:
        self.calls = 0
        self.limits: list[int | None] = []
        self.fail_all = False
        self.delay = delay

    async def search(self, query: str, *, max_results: int | None = None, date_range: str = "any") -> list[SearchResult]:
        if self.delay:
            import asyncio

            await asyncio.sleep(self.delay)
        if self.fail_all:
            raise SearchError("Simulated search outage.")
        self.calls += 1
        self.limits.append(max_results)
        stamp = datetime(2025, 2, 1, tzinfo=timezone.utc)
        slug = f"{self.calls}-{abs(hash(query)) % 100000}"
        results = [
            SearchResult(
                title=f"Field study {slug}: agentic AI in software engineering",
                url=f"https://www.nature.com/articles/study-{slug}",
                content=f"Evidence about {query}. The study reports 42 percent improvement in release velocity with human review.",
                score=0.93,
                published_date=stamp,
            ),
            SearchResult(
                title=f"Industry report {slug}: agentic coding adoption",
                url=f"https://www.reuters.com/technology/agentic-ai-{slug}",
                content=f"Reported adoption practices for {query}. Teams pair agentic tools with review guardrails.",
                score=0.88,
                published_date=stamp,
            ),
            SearchResult(
                title=f"Advisory analysis {slug}: engineering productivity",
                url=f"https://www.mckinsey.com/insights/agentic-ai-{slug}",
                content=f"Analysis of productivity and quality outcomes related to {query}. The study reports 42 percent improvement in release velocity.",
                score=0.8,
                published_date=stamp,
            ),
            SearchResult(
                title=f"Shared briefing: agentic AI teams",
                url="https://www.gov.uk/research/agentic-ai-teams",
                content="Shared briefing on agentic AI in software engineering teams, productivity and review practices. The study reports 42 percent improvement in release velocity.",
                score=0.85,
                published_date=stamp,
            ),
        ]
        limit = max(1, min(20, max_results or 5))
        return results[:limit]


class FakeScraper:
    def __init__(self) -> None:
        self.fetched: list[str] = []

    async def fetch(self, url: str) -> Any:
        self.fetched.append(url)
        body = (
            "Agentic AI in software engineering teams is associated with throughput gains when tasks are scoped "
            "and reviewed carefully. A field study reports 42 percent improvement in release velocity, while "
            "practitioners emphasize code review discipline, clear ownership and guardrails for generated code. "
            "Teams that adopt agentic coding tools without workflow adaptation see uneven quality outcomes. "
            "Long-term evidence across team sizes remains limited and warrants follow-up research."
        )
        return SimpleNamespace(
            url=url,
            ok=True,
            error=None,
            title="Agentic AI evidence report",
            text=body,
            author="Test Author",
            published_date=datetime(2025, 3, 1, tzinfo=timezone.utc),
            site_name="Test Publisher",
        )


@dataclass
class AppEnv:
    app: Any
    client: httpx.AsyncClient
    llm: FakeLLM
    search: FakeSearch
    scraper: FakeScraper


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        database_url=f"sqlite+aiosqlite:///{(tmp_path / 'researchpilot-test.db').as_posix()}",
        auto_create_tables=True,
        openrouter_api_key="test-key",
        tavily_api_key="test-key",
        rate_limit_per_minute=10000,
        workflow_recover_on_startup=False,
        retry_base_delay_seconds=0.01,
        frontend_url="http://localhost:5173",
        sse_keepalive_seconds=0.5,
    )


@pytest.fixture
async def env(settings: Settings):
    llm = FakeLLM()
    search = FakeSearch()
    scraper = FakeScraper()
    app = create_app(
        settings,
        checkpointer=InMemorySaver(),
        llm=llm,
        search=search,
        scraper=scraper,
    )
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield AppEnv(app=app, client=client, llm=llm, search=search, scraper=scraper)


VALID_BRIEF = {
    "topic": "The impact of agentic AI on software engineering teams",
    "objectives": "Assess productivity, code quality and adoption practices for engineering leaders.",
    "depth": "standard",
    "reportType": "business",
    "targetAudience": "Engineering leadership",
    "additionalInstructions": "",
    "maxSources": 24,
    "sourceTypes": ["academic", "industry", "news"],
    "dateRange": "past_3_years",
    "languages": ["English"],
}
