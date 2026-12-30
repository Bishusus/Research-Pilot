"""LangGraph node implementations for the ResearchPilot workflow.

Flow:
    plan -> await_plan (interrupt) -> execute_research -> evaluate_sources
         -> synthesize -> await_findings (interrupt) -> finalize

The graph pauses at two human checkpoints (plan approval and findings approval).
LangGraph's checkpointer stores the paused state, so both checkpoints survive
process restarts and can be resumed later.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from langgraph.types import interrupt
from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload

from app.agents.coverage import evaluate_coverage as evaluate_question_coverage
from app.agents.evaluator import SourceEvaluator
from app.agents.evidence_extractor import EvidenceExtractor
from app.agents.planner import (
    PlannerAgent,
    estimated_duration_for,
    estimated_sources_for,
)
from app.agents.researcher import ResearcherAgent
from app.agents.synthesizer import SynthesizerAgent, build_claims
from app.agents.verifier import verify_source
from app.core.errors import AppError, LLMError, SearchError, WorkflowError
from app.graph.state import ResearchState, WorkflowDeps
from app.models.evidence import EvidenceItem, ResearchClaim, ResearchFinding
from app.models.research import (
    STATUS_AWAITING_FINDINGS,
    STATUS_AWAITING_PLAN,
    STATUS_CANCELLED,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_FINDINGS_APPROVED,
    STATUS_RESEARCHING,
    Research,
    ResearchQuestion,
)
from app.models.source import ResearchSource
from app.schemas.planning import ResearchConfigSchema
from app.services.progress import (
    STAGE_INDEX,
    STAGES,
    stage_progress,
)
from app.utils.ids import new_id
from app.utils.text import iso, iso_required, parse_date, truncate_text, utcnow

logger = logging.getLogger(__name__)


class WorkflowCancelled(Exception):
    """Raised inside a node when the research was cancelled while running."""


async def _load_research(session, research_id: str, *, with_sources: bool = False) -> Research | None:
    options = [selectinload(Research.questions), selectinload(Research.reports)]
    if with_sources:
        options.append(selectinload(Research.sources))
    result = await session.execute(select(Research).options(*options).where(Research.id == research_id))
    return result.scalar_one_or_none()


def _config_of(research: Research) -> ResearchConfigSchema:
    return ResearchConfigSchema.model_validate(research.config)


def _source_prompt_dict(source: ResearchSource) -> dict[str, Any]:
    return {
        "id": source.id,
        "title": source.title,
        "url": source.url,
        "domain": source.domain,
        "published_date": iso(source.published_date),
        "snippet": source.snippet,
        "extracted_content": source.extracted_content,
        "source_type": source.source_type,
    }


def _stage_or_default(stage: str | None) -> str:
    return stage if stage in STAGE_INDEX else "requirements"


def _evidence_prompt_dict(item: EvidenceItem) -> dict[str, Any]:
    return {
        "evidence_id": item.id,
        "source_id": item.source_id,
        "research_question_id": item.research_question_id,
        "claim": item.claim,
        "supporting_text": item.supporting_text,
        "evidence_type": item.evidence_type,
        "numerical_value": item.numerical_value,
        "unit": item.unit,
        "population_or_sample": item.population_or_sample,
        "sample_size": getattr(item, "sample_size", None),
        "comparison_group": getattr(item, "comparison_group", None),
        "methodology": getattr(item, "methodology", None),
        "source_location": getattr(item, "source_location", None),
        "publication_date": iso(item.publication_date),
        "limitations": item.limitations,
        "confidence": item.confidence,
    }


async def _load_evidence(session, research_id: str) -> list[EvidenceItem]:
    rows = await session.execute(
        select(EvidenceItem).where(EvidenceItem.research_id == research_id).order_by(EvidenceItem.created_at.asc())
    )
    return list(rows.scalars())


class WorkflowNodes:
    def __init__(self, deps: WorkflowDeps) -> None:
        self.deps = deps
        self.planner = PlannerAgent(deps.llm)
        self.executor = ResearcherAgent(deps.search, deps.scraper, deps.settings)
        self.evaluator = SourceEvaluator(deps.llm)
        self.evidence_extractor = EvidenceExtractor(deps.llm)
        self.synthesizer = SynthesizerAgent(deps.llm)

    # ------------------------------------------------------------------
    # Stage 1: Planning
    # ------------------------------------------------------------------
    async def plan(self, state: ResearchState) -> ResearchState:
        research_id = state["research_id"]
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            config = _config_of(research)
            research.current_stage = "requirements"
            research.progress = 2.0
            research.updated_at = utcnow()
            await session.commit()

        # Emit an honest "requirements parsed" activity before calling the model.
        await self.deps.progress.emit(
            research_id,
            stage="requirements",
            progress=stage_progress("requirements", 0.6),
            db_status=STATUS_AWAITING_PLAN,
            event_type="status",
            activity=(
                "system",
                "Interpreting research requirements",
                f"Brief parsed for {config.target_audience}: {config.depth} depth, {config.report_type} report, up to {config.max_sources} sources.",
            ),
        )

        try:
            draft = await self.planner.create_plan(config)
        except ValueError as exc:
            raise LLMError(f"The research planner returned an unusable plan: {exc}") from exc

        now = utcnow()
        questions: list[dict[str, Any]] = []
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            # Re-running the planner node is safe: replace any prior questions.
            await session.execute(
                delete(ResearchQuestion)
                .where(ResearchQuestion.research_id == research_id)
                .execution_options(synchronize_session=False)
            )
            await session.flush()

            question_payloads: list[dict[str, Any]] = []
            for index, question_draft in enumerate(draft.questions):
                question_id = new_id("q")
                text = " ".join(question_draft.text.split())
                rationale = " ".join(question_draft.rationale.split())
                row = ResearchQuestion(
                    id=question_id,
                    research_id=research_id,
                    question=text,
                    rationale=rationale,
                    status="pending",
                    order_index=index,
                    source_ids=[],
                )
                session.add(row)
                question_payloads.append(
                    {"id": question_id, "text": text, "rationale": rationale, "status": "pending"}
                )
            plan_meta = {
                "objectiveSummary": " ".join(draft.objective_summary.split()),
                "methodology": [" ".join(step.split()) for step in draft.methodology if step.strip()],
                "researchAreas": [
                    {"title": " ".join(area.title.split()), "description": " ".join(area.description.split())}
                    for area in draft.research_areas
                ],
                "estimatedDuration": estimated_duration_for(config),
                "estimatedSources": estimated_sources_for(config),
                "createdAt": iso_required(now),
            }
            research.plan_meta = plan_meta
            research.status = STATUS_AWAITING_PLAN
            research.progress = 25.0
            research.current_stage = "questions"
            research.updated_at = now
            await session.commit()

        await self.deps.progress.emit(
            research_id,
            stage="questions",
            progress=25.0,
            db_status=STATUS_AWAITING_PLAN,
            event_type="awaiting_plan",
            activity=(
                "system",
                "Research plan ready for review",
                f"{len(question_payloads)} research questions and a {len(plan_meta['methodology'])}-step methodology are ready. Research starts only after approval.",
            ),
        )

        plan = {
            "id": research_id,
            "objectiveSummary": plan_meta["objectiveSummary"],
            "questions": question_payloads,
            "methodology": plan_meta["methodology"],
            "researchAreas": plan_meta["researchAreas"],
            "estimatedDuration": plan_meta["estimatedDuration"],
            "estimatedSources": plan_meta["estimatedSources"],
            "createdAt": plan_meta["createdAt"],
        }
        return {"plan": plan}

    # ------------------------------------------------------------------
    # Human checkpoint 1: Plan approval (interrupt only; no side effects)
    # ------------------------------------------------------------------
    async def await_plan(self, state: ResearchState) -> ResearchState:
        plan = state.get("plan") or {}
        decision = interrupt(
            {
                "type": "plan_approval",
                "researchId": state["research_id"],
                "questions": plan.get("questions", []),
            }
        )
        if isinstance(decision, dict):
            approved = bool(decision.get("approved", False))
            questions = decision.get("questions") if isinstance(decision.get("questions"), list) else None
        else:
            approved, questions = False, None
        return {"approved_plan": approved, "approved_questions": questions}

    # ------------------------------------------------------------------
    # Stage 2 + collection: Search and extract evidence
    # ------------------------------------------------------------------
    async def execute_research(self, state: ResearchState) -> ResearchState:
        research_id = state["research_id"]
        now = utcnow()
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            config = _config_of(research)
            questions = [
                {"id": q.id, "text": q.question, "rationale": q.rationale, "status": q.status}
                for q in research.questions
            ]
            if not questions:
                raise WorkflowError("The research plan has no questions to investigate.")
            research.status = STATUS_RESEARCHING
            research.started_at = research.started_at or now
            research.plan_approved_at = research.plan_approved_at or now
            research.error_message = None
            research.progress = 25.0
            research.current_stage = "searching"
            research.updated_at = now
            for question in research.questions:
                question.status = "investigating"
                question.findings = None
                question.confidence = None
                question.coverage_status = None
                question.coverage = None
                question.source_ids = []
            # Idempotency for workflow recovery: clear partially collected downstream artifacts.
            for model in (ResearchClaim, ResearchFinding, EvidenceItem, ResearchSource):
                await session.execute(
                    delete(model).where(model.research_id == research_id).execution_options(synchronize_session=False)
                )
            await session.commit()

        await self.deps.progress.emit(
            research_id,
            stage="searching",
            progress=25.0,
            db_status=STATUS_RESEARCHING,
            event_type="status",
            activity=(
                "system",
                "Research plan approved",
                f"Starting web research for {len(questions)} approved questions. Up to {config.max_sources} sources will be screened.",
            ),
        )

        collected_so_far = 0
        extracted_so_far = 0

        async def emit(stage: str, fraction: float, activity_type: str, title: str, detail: str) -> None:
            nonlocal collected_so_far, extracted_so_far
            counts_override: dict[str, int] | None = None
            if stage == "collecting":
                if title.startswith("Source collected"):
                    collected_so_far += 1
                    extracted_so_far += 1
                elif title.startswith("Limited extraction"):
                    collected_so_far += 1
                counts_override = {
                    "sources_discovered": collected_so_far,
                    "evidence_collected": extracted_so_far,
                }
            await self.deps.progress.emit(
                research_id,
                stage=stage,
                progress=stage_progress(stage, fraction),
                db_status=STATUS_RESEARCHING,
                activity=(activity_type, title, detail),
                counts_override=counts_override,
            )

        collection = await self.executor.collect(config, questions, emit)

        # Persist every collected candidate. Screening marks accepted/rejected later.
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status in {STATUS_CANCELLED, STATUS_FAILED}:
                raise WorkflowCancelled()
            for candidate in collection.candidates:
                session.add(
                    ResearchSource(
                        id=new_id("src"),
                        research_id=research_id,
                        question_id=candidate.question_id,
                        title=candidate.title[:500],
                        url=candidate.url,
                        domain=candidate.domain[:255],
                        published_date=candidate.published_date,
                        author=candidate.author,
                        snippet=candidate.snippet,
                        source_type=candidate.source_type,
                        extracted_content=candidate.extracted_content,
                        relevance_score=None,
                        credibility_assessment=None,
                        accepted=False,
                        verification_status="pending",
                        search_score=candidate.search_score,
                        source_metadata=candidate.source_metadata,
                    )
                )
            research.current_stage = "collecting"
            research.progress = stage_progress("collecting", 1.0)
            research.updated_at = utcnow()
            await session.commit()

        # Emit the completion snapshot with the real persisted counts.
        await self.deps.progress.emit(
            research_id,
            stage="collecting",
            progress=stage_progress("collecting", 1.0),
            db_status=STATUS_RESEARCHING,
            activity=(
                "evidence",
                "Evidence collection saved",
                f"{len(collection.candidates)} candidate sources stored for screening"
                + (f"; {collection.failed_questions} question search(es) failed and will be flagged in the findings." if collection.failed_questions else "."),
            ),
        )
        return {"error": None}

    # ------------------------------------------------------------------
    # Source verification: accessibility, content and genuine metadata
    # ------------------------------------------------------------------
    async def verify_sources(self, state: ResearchState) -> ResearchState:
        research_id = state["research_id"]
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id, with_sources=True)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            config = _config_of(research)
            pending = [
                source
                for source in research.sources
                if source.verification_status in {"pending", "unverified"}
            ]
            if not pending:
                return {}
            question_by_id = {question.id: question.question for question in research.questions}
            min_chars = max(40, self.deps.settings.verification_min_content_chars)
            status_counts = {"verified": 0, "partially_verified": 0, "unverified": 0}
            flagged = 0
            for source in pending:
                verification = verify_source(
                    {
                        "url": source.url,
                        "domain": source.domain,
                        "title": source.title,
                        "author": source.author,
                        "published_date": source.published_date,
                        "source_type": source.source_type,
                        "snippet": source.snippet,
                        "extracted_content": source.extracted_content,
                        "source_metadata": source.source_metadata,
                    },
                    question_text=question_by_id.get(source.question_id or ""),
                    topic_text=f"{config.topic} {config.objectives}",
                    min_content_chars=min_chars,
                )
                source.verification_status = verification.status
                source.verification = verification.model_dump(by_alias=False)
                source.source_metadata = {
                    **(source.source_metadata or {}),
                    "verification_status": verification.status,
                    "verified_content": verification.content_available,
                    "prompt_injection_flags": verification.prompt_injection_flags,
                }
                if not verification.content_available:
                    source.accepted = False
                status_counts[verification.status] = status_counts.get(verification.status, 0) + 1
                if verification.prompt_injection_flags:
                    flagged += 1
            research.current_stage = "evaluating"
            research.progress = stage_progress("evaluating", 0.03)
            research.updated_at = utcnow()
            await session.commit()

        await self.deps.progress.emit(
            research_id,
            stage="evaluating",
            progress=stage_progress("evaluating", 0.04),
            db_status=STATUS_RESEARCHING,
            activity=(
                "analysis",
                "Source verification complete",
                f"{status_counts.get('verified', 0)} source(s) verified with readable page content, "
                f"{status_counts.get('partially_verified', 0)} partially verified, {status_counts.get('unverified', 0)} unverified. "
                + (f"{flagged} source(s) contained instruction-like text and were treated only as untrusted data. " if flagged else "")
                + "Missing metadata was recorded as unavailable, not invented.",
            ),
        )
        return {}

    # ------------------------------------------------------------------
    # Stage 3: Source evaluation with explicit criteria
    # ------------------------------------------------------------------
    async def evaluate_sources(self, state: ResearchState) -> ResearchState:
        research_id = state["research_id"]
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id, with_sources=True)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            config = _config_of(research)
            all_sources = list(research.sources)
            if not all_sources:
                raise SearchError("No collected sources were available to evaluate.")
            pending = [
                source
                for source in all_sources
                if source.verification_status in {"verified", "partially_verified"}
                and source.credibility_assessment is None
            ]
            question_by_id = {question.id: question.question for question in research.questions}

        evaluations = []
        llm_screened = True
        if pending:
            await self.deps.progress.emit(
                research_id,
                stage="evaluating",
                progress=stage_progress("evaluating", 0.15),
                db_status=STATUS_RESEARCHING,
                activity=(
                    "analysis",
                    "Evaluating source quality criteria",
                    f"Assessing relevance, recency, methodological transparency, authority, independence, evidence quality and conflicts of interest for {len(pending)} source(s).",
                ),
            )
            prompt_sources = []
            for source in pending:
                question_text = question_by_id.get(source.question_id or "")
                prompt_sources.append(
                    {
                        "id": source.id,
                        "title": source.title,
                        "url": source.url,
                        "domain": source.domain,
                        "published_date": source.published_date,
                        "snippet": source.snippet,
                        "extracted_content": source.extracted_content,
                        "source_type": source.source_type,
                        "question_text": question_text,
                        "verification_status": source.verification_status,
                        "verified_content": bool((source.verification or {}).get("content_available")),
                    }
                )
            evaluations, llm_screened = await self.evaluator.evaluate(config, prompt_sources)
        by_id = {evaluation.source_id: evaluation for evaluation in evaluations}

        accepted_count = 0
        rejected_count = 0
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id, with_sources=True)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            for source in research.sources:
                evaluation = by_id.get(source.id)
                if evaluation is None:
                    if not source.accepted:
                        rejected_count += 1
                    else:
                        accepted_count += 1
                    continue
                source.relevance_score = evaluation.relevance_score
                verified_content = bool((source.verification or {}).get("content_available"))
                source.accepted = bool(evaluation.accepted and verified_content)
                assessment = evaluation.model_dump(by_alias=False)
                assessment["llm_screened"] = llm_screened
                assessment["credibility_level"] = evaluation.credibility_level
                assessment["criteria"] = evaluation.criteria
                assessment["source_class"] = evaluation.source_class
                assessment["rejection_reasons"] = evaluation.rejection_reasons
                if not verified_content:
                    assessment.setdefault("concerns", []).append(
                        "Page content was not verified from the fetched page, so it cannot support findings."
                    )
                source.credibility_assessment = assessment
                source.evaluation_criteria = evaluation.criteria
                source.source_metadata = {
                    **(source.source_metadata or {}),
                    "llm_screened": llm_screened,
                    "verified_content": verified_content,
                    "source_class": evaluation.source_class,
                    "rejection_reasons": evaluation.rejection_reasons,
                }
                if source.accepted:
                    accepted_count += 1
                else:
                    rejected_count += 1
            research.current_stage = "evaluating"
            research.progress = stage_progress("evaluating", 0.75)
            research.updated_at = utcnow()
            await session.commit()

        if pending:
            screening_note = (
                "AI-assisted screening with transparent metadata heuristics."
                if llm_screened
                else "AI screening was unavailable, so transparent metadata heuristics were used. Check source limitations before relying on findings."
            )
            await self.deps.progress.emit(
                research_id,
                stage="evaluating",
                progress=stage_progress("evaluating", 0.85),
                db_status=STATUS_RESEARCHING,
                activity=(
                    "analysis",
                    "Source screening scored",
                    f"{accepted_count} accepted and {rejected_count} filtered out. {screening_note}",
                ),
            )

        if accepted_count == 0:
            raise SearchError(
                "No sources passed verification, relevance and quality screening. Try a broader topic, different source preferences, or a different date range."
            )

        await self.deps.progress.emit(
            research_id,
            stage="evaluating",
            progress=stage_progress("evaluating", 1.0),
            db_status=STATUS_RESEARCHING,
            activity=(
                "evidence",
                "Source evaluation complete",
                f"{accepted_count} source(s) retained for evidence extraction. Criteria scores are screening signals, not verified ratings.",
            ),
        )
        return {}

    # ------------------------------------------------------------------
    # Evidence extraction: grounded items linked to source and question
    # ------------------------------------------------------------------
    async def extract_evidence(self, state: ResearchState) -> ResearchState:
        research_id = state["research_id"]
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id, with_sources=True)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            config = _config_of(research)
            questions = [
                {"id": question.id, "text": question.question, "rationale": question.rationale, "status": question.status}
                for question in research.questions
            ]
            question_by_id = {question.id: question.question for question in research.questions}
            existing_sources_set = set(
                (
                    await session.execute(
                        select(EvidenceItem.source_id).where(EvidenceItem.research_id == research_id)
                    )
                ).scalars()
            )
            sources_payload = []
            for source in research.sources:
                if not source.accepted or source.id in existing_sources_set:
                    continue
                if not bool((source.verification or {}).get("content_available")):
                    continue
                sources_payload.append(
                    {
                        "id": source.id,
                        "question_id": source.question_id,
                        "question_text": question_by_id.get(source.question_id or ""),
                        "title": source.title,
                        "url": source.url,
                        "domain": source.domain,
                        "published_date": source.published_date,
                        "snippet": source.snippet,
                        "extracted_content": source.extracted_content,
                        "source_type": source.source_type,
                    }
                )

        if not sources_payload:
            return {}

        await self.deps.progress.emit(
            research_id,
            stage="evaluating",
            progress=stage_progress("evaluating", 0.95),
            db_status=STATUS_RESEARCHING,
            activity=(
                "evidence",
                "Extracting grounded evidence",
                f"Extracting claims, statistics, context and limitations from {len(sources_payload)} verified source(s) for the approved questions.",
            ),
        )
        outcome = await self.evidence_extractor.extract(
            config,
            questions,
            sources_payload,
            max_items_per_source=self.deps.settings.evidence_max_items_per_source,
            batch_size=self.deps.settings.evidence_max_sources_per_batch,
        )
        if outcome.total_batches and outcome.llm_failed_batches == outcome.total_batches:
            raise LLMError(
                "Evidence extraction failed for every source batch. The research is stopped instead of generating an unsupported synthesis."
            )

        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            for item in outcome.items:
                session.add(
                    EvidenceItem(
                        id=new_id("ev"),
                        research_id=research_id,
                        source_id=item["source_id"],
                        research_question_id=item["research_question_id"],
                        claim=item["claim"],
                        supporting_text=item["supporting_text"],
                        evidence_type=item["evidence_type"],
                        numerical_value=item.get("numerical_value"),
                        unit=item.get("unit"),
                        population_or_sample=item.get("population_or_sample"),
                        sample_size=item.get("sample_size"),
                        comparison_group=item.get("comparison_group"),
                        methodology=item.get("methodology"),
                        source_location=item.get("source_location"),
                        publication_date=parse_date(item.get("publication_date")),
                        limitations=item.get("limitations") or "",
                        confidence=item.get("confidence") or "medium",
                        verified=True,
                    )
                )
            research.current_stage = "evaluating"
            research.progress = stage_progress("evaluating", 1.0)
            research.updated_at = utcnow()
            await session.commit()

        await self.deps.progress.emit(
            research_id,
            stage="evaluating",
            progress=stage_progress("evaluating", 1.0),
            db_status=STATUS_RESEARCHING,
            activity=(
                "evidence",
                "Evidence extraction complete",
                f"Stored {len(outcome.items)} grounded evidence item(s) from {len(sources_payload)} source(s)"
                + (f"; {outcome.rejected} ungrounded or incomplete item(s) were rejected." if outcome.rejected else "."),
            ),
        )
        return {}

    # ------------------------------------------------------------------
    # Research coverage: fully / partially / insufficient / conflicting
    # ------------------------------------------------------------------
    async def evaluate_coverage(self, state: ResearchState) -> ResearchState:
        research_id = state["research_id"]
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id, with_sources=True)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            evidence_rows = await _load_evidence(session, research_id)
            questions = [
                {"id": question.id, "text": question.question, "rationale": question.rationale, "status": question.status}
                for question in research.questions
            ]
            additional_counts = dict(state.get("additional_counts") or {})
            coverage = evaluate_question_coverage(
                questions,
                [_evidence_prompt_dict(item) for item in evidence_rows],
                min_evidence=self.deps.settings.coverage_min_evidence_per_question,
                additional_searches=additional_counts,
                source_domains={source.id: source.domain for source in research.sources},
            )
            coverage_by_question = {row.question_id: row for row in coverage}
            for question in research.questions:
                row = coverage_by_question.get(question.id)
                if row is None:
                    continue
                question.coverage_status = row.status
                question.coverage = row.model_dump(by_alias=True)
            research.current_stage = "analyzing"
            research.progress = stage_progress("analyzing", 0.2)
            research.updated_at = utcnow()
            await session.commit()

        status_totals: dict[str, int] = {}
        for row in coverage:
            status_totals[row.status] = status_totals.get(row.status, 0) + 1
        insufficient = [row.question_id for row in coverage if row.status == "insufficient_evidence"]
        rounds_used = int(state.get("additional_rounds") or 0)
        max_rounds = max(0, int(self.deps.settings.coverage_max_additional_rounds))
        needs_additional = bool(insufficient) and rounds_used < max_rounds
        next_step = (
            " Running a bounded additional search for questions with insufficient evidence."
            if needs_additional
            else (" Remaining gaps will be acknowledged explicitly in the report." if insufficient else "")
        )
        await self.deps.progress.emit(
            research_id,
            stage="analyzing",
            progress=stage_progress("analyzing", 0.3),
            db_status=STATUS_RESEARCHING,
            activity=(
                "analysis",
                "Research coverage evaluated",
                f"Fully supported: {status_totals.get('fully_supported', 0)}; partially supported: {status_totals.get('partially_supported', 0)}; "
                f"conflicting evidence: {status_totals.get('conflicting_evidence', 0)}; insufficient evidence: {status_totals.get('insufficient_evidence', 0)}.{next_step}",
            ),
        )
        return {
            "coverage_insufficient": insufficient,
            "needs_additional_research": needs_additional,
        }

    # ------------------------------------------------------------------
    # Bounded additional research for insufficient-evidence questions
    # ------------------------------------------------------------------
    async def additional_research(self, state: ResearchState) -> ResearchState:
        research_id = state["research_id"]
        insufficient = list(state.get("coverage_insufficient") or [])
        rounds_used = int(state.get("additional_rounds") or 0)
        max_rounds = max(0, int(self.deps.settings.coverage_max_additional_rounds))
        if not insufficient or rounds_used >= max_rounds:
            return {"needs_additional_research": False}

        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            config = _config_of(research)
            wanted = set(insufficient)
            questions = [
                {"id": question.id, "text": question.question, "rationale": question.rationale, "status": question.status}
                for question in research.questions
                if question.id in wanted
            ]
            research.current_stage = "analyzing"
            research.progress = stage_progress("analyzing", 0.35)
            research.updated_at = utcnow()
            await session.commit()

        if not questions:
            return {"needs_additional_research": False}

        await self.deps.progress.emit(
            research_id,
            stage="analyzing",
            progress=stage_progress("analyzing", 0.35),
            db_status=STATUS_RESEARCHING,
            activity=(
                "search",
                "Additional research started",
                f"Re-searching {len(questions)} question(s) with a different evidence-oriented query because coverage was insufficient.",
            ),
        )

        async def emit(stage: str, fraction: float, activity_type: str, title: str, detail: str) -> None:
            await self.deps.progress.emit(
                research_id,
                stage="analyzing",
                progress=stage_progress("analyzing", 0.35 + 0.15 * max(0.0, min(1.0, fraction))),
                db_status=STATUS_RESEARCHING,
                activity=(activity_type, f"Additional research: {title}", detail),
            )

        added = 0
        search_failed = False
        try:
            collection = await self.executor.collect(
                config,
                questions,
                emit,
                extra_query_terms="statistics evidence data study report",
            )
            async with self.deps.session_factory() as session:
                research = await _load_research(session, research_id, with_sources=True)
                if research is None:
                    raise WorkflowError("Research project no longer exists.")
                if research.status == STATUS_CANCELLED:
                    raise WorkflowCancelled()
                from app.utils.text import canonicalize_url

                existing_urls = {
                    canonicalize_url(source.url) or source.url for source in research.sources
                }
                for candidate in collection.candidates:
                    canonical = canonicalize_url(candidate.url) or candidate.url
                    if canonical in existing_urls:
                        continue
                    existing_urls.add(canonical)
                    session.add(
                        ResearchSource(
                            id=new_id("src"),
                            research_id=research_id,
                            question_id=candidate.question_id,
                            title=candidate.title[:500],
                            url=candidate.url,
                            domain=candidate.domain[:255],
                            published_date=candidate.published_date,
                            author=candidate.author,
                            snippet=candidate.snippet,
                            source_type=candidate.source_type,
                            extracted_content=candidate.extracted_content,
                            relevance_score=None,
                            credibility_assessment=None,
                            accepted=False,
                            verification_status="pending",
                            search_score=candidate.search_score,
                            source_metadata={**candidate.source_metadata, "additional_round": rounds_used + 1},
                        )
                    )
                    added += 1
                research.current_stage = "analyzing"
                research.progress = stage_progress("analyzing", 0.5)
                research.updated_at = utcnow()
                await session.commit()
        except SearchError as exc:
            search_failed = True
            logger.warning("Additional research search failed for %s: %s", research_id, exc.message)
        except WorkflowCancelled:
            raise

        counts = dict(state.get("additional_counts") or {})
        for question in questions:
            counts[question["id"]] = counts.get(question["id"], 0) + 1
        detail = (
            f"Additional search failed ({'search API error'}) for {len(questions)} question(s); the gap will be acknowledged in the report."
            if search_failed
            else f"Added {added} new candidate source(s) for {len(questions)} question(s); re-verifying and re-checking coverage."
        )
        await self.deps.progress.emit(
            research_id,
            stage="analyzing",
            progress=stage_progress("analyzing", 0.5),
            db_status=STATUS_RESEARCHING,
            activity=("search", "Additional research complete", detail),
        )
        return {
            "additional_rounds": rounds_used + 1,
            "additional_counts": counts,
            "needs_additional_research": False,
        }

    # ------------------------------------------------------------------
    # Stage 4: Synthesis (analysis + synthesis events, then human checkpoint 2)
    # ------------------------------------------------------------------
    async def synthesize(self, state: ResearchState) -> ResearchState:
        research_id = state["research_id"]
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id, with_sources=True)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            config = _config_of(research)
            questions = [
                {"id": q.id, "text": q.question, "rationale": q.rationale, "status": q.status}
                for q in research.questions
            ]
            accepted_rows = [s for s in research.sources if s.accepted]
            accepted_rows.sort(key=lambda s: (s.relevance_score or 0), reverse=True)
            # Cap prompt size for very large comprehensive runs.
            accepted_rows = accepted_rows[:60]
            if not accepted_rows:
                raise SearchError("No accepted sources were available for synthesis.")
            evidence_rows = await _load_evidence(session, research_id)
            coverage_rows = [question.coverage for question in research.questions if question.coverage]

        domains = sorted({source.domain for source in accepted_rows})
        dated = sum(1 for source in accepted_rows if source.published_date is not None)
        await self.deps.progress.emit(
            research_id,
            stage="analyzing",
            progress=stage_progress("analyzing", 0.6),
            db_status=STATUS_RESEARCHING,
            activity=(
                "analysis",
                "Analyzing evidence",
                f"Comparing {len(evidence_rows)} extracted evidence items across {len(accepted_rows)} accepted sources from {len(domains)} domains for {len(questions)} research questions.",
            ),
        )
        await self.deps.progress.emit(
            research_id,
            stage="analyzing",
            progress=stage_progress("analyzing", 0.8),
            db_status=STATUS_RESEARCHING,
            activity=(
                "analysis",
                "Evidence base organized for synthesis",
                f"{dated} of {len(accepted_rows)} accepted sources include a publication date; evidence items and coverage status were passed to synthesis.",
            ),
        )

        sources_payload = [_source_prompt_dict(source) for source in accepted_rows]
        evidence_payload = [_evidence_prompt_dict(item) for item in evidence_rows]
        await self.deps.progress.emit(
            research_id,
            stage="synthesizing",
            progress=stage_progress("synthesizing", 0.2),
            db_status=STATUS_RESEARCHING,
            activity=(
                "system",
                "Synthesizing research",
                f"Building evidence-grounded findings, claims, statistics, contradictions and gaps from {len(evidence_payload)} evidence item(s) across {len(accepted_rows)} accepted sources.",
            ),
        )

        result, validation = await self.synthesizer.synthesize(
            config,
            questions,
            sources_payload,
            evidence_payload,
            coverage_rows,
        )
        result_payload = result.model_dump(by_alias=True)
        answered_count = 0
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            findings_by_question = {item.question_id: item for item in result.question_findings}
            for question in research.questions:
                finding = findings_by_question.get(question.id)
                if finding is None:
                    question.status = "pending"
                    question.findings = None
                    question.source_ids = []
                    question.confidence = "low"
                    continue
                question.findings = finding.findings
                question.source_ids = list(finding.supporting_source_ids)
                question.confidence = finding.confidence
                question.source_ids = list(finding.supporting_source_ids)
                question.coverage_status = finding.coverage_status or question.coverage_status
                question.status = "answered" if finding.answered else "pending"
                if finding.answered:
                    answered_count += 1
            research.result = result_payload
            research.findings_approved = False
            research.current_stage = "synthesizing"
            research.progress = stage_progress("synthesizing", 0.8)
            research.updated_at = utcnow()

            await session.execute(
                delete(ResearchFinding).where(ResearchFinding.research_id == research_id).execution_options(synchronize_session=False)
            )
            await session.execute(
                delete(ResearchClaim).where(ResearchClaim.research_id == research_id).execution_options(synchronize_session=False)
            )
            for finding in result_payload.get("findings") or []:
                question_ids = list(finding.get("questionIds") or [])
                session.add(
                    ResearchFinding(
                        id=str(finding.get("findingId")),
                        research_id=research_id,
                        research_question_id=question_ids[0] if question_ids else None,
                        title=str(finding.get("title") or ""),
                        explanation=str(finding.get("explanation") or ""),
                        evidence_ids=list(finding.get("evidenceIds") or []),
                        source_ids=list(finding.get("sourceIds") or []),
                        question_ids=question_ids,
                        confidence=str(finding.get("confidence") or "medium"),
                        limitations=str(finding.get("limitations") or ""),
                    )
                )
            for claim in result.claims:
                session.add(
                    ResearchClaim(
                        id=str(claim.get("claimId")),
                        research_id=research_id,
                        claim_text=str(claim.get("claimText")),
                        evidence_ids=list(claim.get("evidenceIds") or []),
                        source_ids=list(claim.get("sourceIds") or []),
                        confidence=str(claim.get("confidence") or "medium"),
                        verification_status=str(claim.get("verificationStatus") or "unverified"),
                        question_id=claim.get("questionId"),
                        limitations=str(claim.get("limitations") or ""),
                    )
                )
            await session.commit()

        validation_detail = "; ".join(validation.notes) if validation.notes else "all citations and statistics passed source checks"
        await self.deps.progress.emit(
            research_id,
            stage="synthesizing",
            progress=stage_progress("synthesizing", 0.85),
            db_status=STATUS_RESEARCHING,
            activity=(
                "analysis",
                "Synthesis validated",
                f"{len(result.findings)} evidence-backed finding(s), {len(result.statistics)} validated statistic(s). {validation_detail}.",
            ),
        )
        await self.deps.progress.emit(
            research_id,
            stage="synthesizing",
            progress=stage_progress("synthesizing", 0.85),
            db_status=STATUS_RESEARCHING,
            activity=(
                "analysis",
                "Synthesis validated",
                f"{len(result.findings)} evidence-backed finding(s), {len(result.statistics)} validated statistic(s). {validation_detail}.",
            ),
        )
        return {"result": result_payload}

    # ------------------------------------------------------------------
    # Claim verification: every claim must map to stored evidence + sources
    # ------------------------------------------------------------------
    async def verify_claims(self, state: ResearchState) -> ResearchState:
        research_id = state["research_id"]
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id, with_sources=True)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            result = dict(research.result or {})
            evidence_rows = await _load_evidence(session, research_id)
            evidence_payload = [_evidence_prompt_dict(item) for item in evidence_rows]
            valid_source_ids = {source.id for source in research.sources if source.accepted}
            claims = build_claims(result, evidence_payload, valid_source_ids)
            result["claims"] = claims
            research.result = result
            research.updated_at = utcnow()
            await session.execute(
                delete(ResearchClaim).where(ResearchClaim.research_id == research_id).execution_options(synchronize_session=False)
            )
            for claim in claims:
                session.add(
                    ResearchClaim(
                        id=str(claim.get("claimId")),
                        research_id=research_id,
                        claim_text=str(claim.get("claimText")),
                        evidence_ids=list(claim.get("evidenceIds") or []),
                        source_ids=list(claim.get("sourceIds") or []),
                        confidence=str(claim.get("confidence") or "medium"),
                        verification_status=str(claim.get("verificationStatus") or "unverified"),
                        question_id=claim.get("questionId"),
                        limitations=str(claim.get("limitations") or ""),
                    )
                )
            research.status = STATUS_AWAITING_FINDINGS
            research.findings_approved = False
            research.current_stage = "synthesizing"
            research.progress = stage_progress("synthesizing", 1.0)
            research.updated_at = utcnow()
            await session.commit()
            answered_count = sum(1 for question in research.questions if question.status == "answered")
            total_questions = len(research.questions)

        verified = sum(1 for claim in claims if claim.get("verificationStatus") == "verified")
        unsupported = sum(1 for claim in claims if claim.get("verificationStatus") == "unsupported")
        await self.deps.progress.emit(
            research_id,
            stage="synthesizing",
            progress=stage_progress("synthesizing", 1.0),
            db_status=STATUS_AWAITING_FINDINGS,
            event_type="awaiting_review",
            activity=(
                "system",
                "Findings ready for human review",
                f"{answered_count} of {total_questions} research questions answered; {len(result.get('keyDiscoveries') or [])} discoveries, "
                f"{len(result.get('findings') or [])} findings, {len(result.get('statistics') or [])} validated statistics, "
                f"{verified} verified claims and {unsupported} unsupported claims. Approve the findings to generate the final report.",
            ),
        )
        return {"result": result}

    # ------------------------------------------------------------------
    # Human checkpoint 2: Findings approval (interrupt only)
    # ------------------------------------------------------------------
    async def await_findings(self, state: ResearchState) -> ResearchState:
        decision = interrupt(
            {
                "type": "findings_approval",
                "researchId": state["research_id"],
                "result": state.get("result"),
            }
        )
        approved = bool(decision.get("approved", False)) if isinstance(decision, dict) else False
        return {"findings_approved": approved}

    # ------------------------------------------------------------------
    # Finalize after findings approval. Report generation is a separate endpoint.
    # ------------------------------------------------------------------
    async def finalize(self, state: ResearchState) -> ResearchState:
        research_id = state["research_id"]
        async with self.deps.session_factory() as session:
            research = await _load_research(session, research_id)
            if research is None:
                raise WorkflowError("Research project no longer exists.")
            if research.status == STATUS_CANCELLED:
                raise WorkflowCancelled()
            research.findings_approved = True
            research.status = STATUS_FINDINGS_APPROVED
            research.updated_at = utcnow()
            await session.commit()

        await self.deps.progress.emit(
            research_id,
            stage="synthesizing",
            progress=stage_progress("synthesizing", 1.0),
            db_status=STATUS_FINDINGS_APPROVED,
            event_type="awaiting_review",
            activity=(
                "system",
                "Findings approved",
                "The human review checkpoint is complete. Generate the final report when you are ready.",
            ),
        )
        return {"findings_approved": True}


__all__ = [
    "STAGES",
    "WorkflowCancelled",
    "WorkflowNodes",
    "_load_research",
    "_stage_or_default",
    "truncate_text",
]
