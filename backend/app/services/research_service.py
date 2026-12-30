"""Research project business logic: CRUD, approvals, findings and cancellation."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.core.errors import AppError, BadRequestError, ConflictError, LLMError, NotFoundError
from app.models.evidence import EvidenceItem, ResearchClaim, ResearchFinding
from app.models.research import (
    STATUS_AWAITING_FINDINGS,
    STATUS_AWAITING_PLAN,
    STATUS_CANCELLED,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_FINDINGS_APPROVED,
    STATUS_RESEARCHING,
    TERMINAL_STATUSES,
    Research,
    ResearchEvent,
    ResearchQuestion,
)
from app.schemas.planning import (
    DEPTH_ESTIMATED_DURATION,
    DEPTH_TARGET_SOURCES,
    ApprovePlanRequest,
    QuestionInput,
    ResearchAreaSchema,
    ResearchConfigSchema,
    ResearchPlanSchema,
    ResearchQuestionSchema,
)
from app.schemas.research import (
    ActivityItemSchema,
    ApproveFindingsRequest,
    FollowUpRequest,
    FollowUpResponse,
    ResearchMetricsSchema,
    ResearchResponse,
)
from app.schemas.source import (
    FindingsResponse,
    QuestionFindingsSchema,
    ResearchResultSchema,
    SourceDetailSchema,
    SourceSchema,
)
from app.services.progress import api_status_for
from app.services.workflow_manager import WorkflowManager
from app.utils.ids import new_id
from app.utils.text import (
    ensure_utc,
    estimate_hours_saved,
    iso,
    iso_required,
    title_from_topic,
    utcnow,
)

logger = logging.getLogger(__name__)


def result_extra_evidence(result: dict[str, Any] | None) -> int:
    if not result:
        return 0
    return (
        len(result.get("keyDiscoveries") or [])
        + len(result.get("statistics") or [])
        + len(result.get("contradictions") or [])
    )


def elapsed_seconds_for(research: Research) -> float:
    now = utcnow()
    if research.status == STATUS_COMPLETED and research.duration_seconds is not None:
        return round(float(research.duration_seconds), 1)

    def _delta(start: datetime | None) -> float:
        aware = ensure_utc(start)
        if aware is None:
            return 0.0
        return max(0.0, (now - aware).total_seconds())

    if research.started_at:
        return round(_delta(research.started_at), 1)
    if research.plan_approved_at:
        return round(_delta(research.plan_approved_at), 1)
    return 0.0


def _api_verification(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    from app.schemas.evidence import SourceVerificationSchema

    try:
        return SourceVerificationSchema.model_validate(value).model_dump(by_alias=True)
    except Exception:  # noqa: BLE001 - preserve partial historical verification records
        return value


def _api_criteria(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    from app.schemas.evidence import SourceCriteriaSchema

    try:
        return SourceCriteriaSchema.model_validate(value).model_dump(by_alias=True)
    except Exception:  # noqa: BLE001 - preserve partial historical criteria records
        return value


def source_to_schema(source: Any, *, detail: bool = False, evidence_count: int = 0) -> SourceSchema:
    base = dict(
        id=source.id,
        title=source.title,
        url=source.url,
        domain=source.domain,
        published_at=iso(source.published_date),
        author=source.author,
        snippet=source.snippet,
        relevance=round(float(source.relevance_score or 0), 1),
        type=source.source_type if source.source_type in {"academic", "industry", "news", "government", "expert", "other"} else "other",
        accepted=bool(source.accepted),
        verification_status=getattr(source, "verification_status", None) or "unverified",
        verification=_api_verification(getattr(source, "verification", None)),
        evaluation_criteria=_api_criteria(getattr(source, "evaluation_criteria", None)),
        source_class=(getattr(source, "source_metadata", None) or {}).get("source_class")
        or (getattr(source, "credibility_assessment", None) or {}).get("source_class"),
        rejection_reasons=list(
            (getattr(source, "credibility_assessment", None) or {}).get("rejection_reasons")
            or (getattr(source, "source_metadata", None) or {}).get("rejection_reasons")
            or []
        ),
    )
    if detail:
        from app.schemas.source import SourceDetailSchema

        return SourceDetailSchema(
            **base,
            extracted_content=source.extracted_content or "",
            credibility_assessment=source.credibility_assessment,
            search_score=source.search_score,
            question_id=source.question_id,
            evidence_count=evidence_count,
        )
    return SourceSchema(**base)


def _evidence_row_schema(row: Any) -> dict[str, Any]:
    return {
        "evidenceId": row.id,
        "researchId": row.research_id,
        "sourceId": row.source_id,
        "researchQuestionId": row.research_question_id,
        "claim": row.claim,
        "supportingText": row.supporting_text,
        "evidenceType": row.evidence_type,
        "numericalValue": row.numerical_value,
        "unit": row.unit,
        "populationOrSample": row.population_or_sample,
        "sampleSize": getattr(row, "sample_size", None),
        "comparisonGroup": getattr(row, "comparison_group", None),
        "methodology": getattr(row, "methodology", None),
        "sourceLocation": getattr(row, "source_location", None),
        "publicationDate": iso(row.publication_date),
        "limitations": row.limitations or "",
        "confidence": row.confidence or "medium",
        "verified": bool(row.verified),
    }


def _finding_row_schema(row: Any) -> dict[str, Any]:
    return {
        "findingId": row.id,
        "title": row.title,
        "explanation": row.explanation,
        "evidenceIds": list(row.evidence_ids or []),
        "sourceIds": list(row.source_ids or []),
        "questionIds": list(row.question_ids or []),
        "confidence": row.confidence or "medium",
        "limitations": row.limitations or "",
    }


def _claim_row_schema(row: Any) -> dict[str, Any]:
    return {
        "claimId": row.id,
        "claimText": row.claim_text,
        "evidenceIds": list(row.evidence_ids or []),
        "sourceIds": list(row.source_ids or []),
        "confidence": row.confidence or "medium",
        "verificationStatus": row.verification_status or "unverified",
        "questionId": row.question_id,
        "limitations": row.limitations or "",
    }


def accepted_sources(research: Research) -> list[Any]:
    rows = [source for source in research.sources if source.accepted]
    rows.sort(key=lambda source: (float(source.relevance_score or 0), float(source.search_score or 0)), reverse=True)
    return rows


def build_metrics(research: Research, *, evidence_count: int | None = None) -> ResearchMetricsSchema:
    discovered = len(research.sources)
    accepted = [source for source in research.sources if source.accepted]
    accepted_with_text = sum(1 for source in accepted if (source.extracted_content or "").strip())
    extra = result_extra_evidence(research.result)
    answered = sum(1 for question in research.questions if question.status == "answered")
    # Prefer the actual saved evidence item count; fall back to the legacy estimate for old rows.
    evidence_collected = int(evidence_count) if evidence_count and evidence_count > 0 else (accepted_with_text + extra if accepted else extra)
    return ResearchMetricsSchema(
        sources_discovered=discovered,
        sources_accepted=len(accepted),
        questions_total=len(research.questions),
        questions_answered=answered,
        evidence_collected=evidence_collected,
        hours_saved=estimate_hours_saved(len(accepted)),
        duration_seconds=elapsed_seconds_for(research),
    )


def build_plan_schema(research: Research) -> ResearchPlanSchema:
    config = ResearchConfigSchema.model_validate(research.config)
    meta = research.plan_meta or {}
    questions = [
        ResearchQuestionSchema(
            id=question.id,
            text=question.question,
            rationale=question.rationale or "",
            status=question.status if question.status in {"pending", "investigating", "answered"} else "pending",
            confidence=question.confidence if question.confidence in {"high", "medium", "low"} else None,
            coverage_status=question.coverage_status,
            coverage=question.coverage,
        )
        for question in research.questions
    ]
    areas: list[ResearchAreaSchema] = []
    for item in meta.get("researchAreas") or []:
        try:
            areas.append(ResearchAreaSchema.model_validate(item))
        except Exception:  # noqa: BLE001 - skip malformed planning metadata
            continue
    return ResearchPlanSchema(
        id=research.id,
        config=config,
        objective_summary=str(meta.get("objectiveSummary") or research.research_objective or config.objectives),
        questions=questions,
        methodology=[str(step) for step in (meta.get("methodology") or [])],
        research_areas=areas,
        estimated_duration=str(meta.get("estimatedDuration") or DEPTH_ESTIMATED_DURATION[config.depth]),
        estimated_sources=int(meta.get("estimatedSources") or min(config.max_sources, DEPTH_TARGET_SOURCES[config.depth])),
        created_at=str(meta.get("createdAt") or iso_required(research.created_at)),
    )


async def load_research(
    session: AsyncSession,
    research_id: str,
    *,
    with_sources: bool = True,
    with_questions: bool = True,
) -> Research | None:
    options = [selectinload(Research.reports)]
    if with_questions:
        options.append(selectinload(Research.questions))
    if with_sources:
        options.append(selectinload(Research.sources))
    result = await session.execute(select(Research).options(*options).where(Research.id == research_id))
    return result.scalar_one_or_none()


async def recent_activities(session: AsyncSession, research_id: str, limit: int = 50) -> list[ActivityItemSchema]:
    rows = list(
        (
            await session.execute(
                select(ResearchEvent)
                .where(ResearchEvent.research_id == research_id)
                .order_by(ResearchEvent.id.desc())
                .limit(limit)
            )
        ).scalars()
    )
    activities: list[ActivityItemSchema] = []
    for event in rows:
        activity = (event.payload or {}).get("activity")
        if not isinstance(activity, dict):
            continue
        try:
            activities.append(ActivityItemSchema.model_validate(activity))
        except Exception:  # noqa: BLE001 - ignore malformed historical activity rows
            continue
    return activities


async def build_research_response(session: AsyncSession, research: Research, *, include_activities: bool = True) -> ResearchResponse:
    config = ResearchConfigSchema.model_validate(research.config)
    questions = [
        ResearchQuestionSchema(
            id=question.id,
            text=question.question,
            rationale=question.rationale or "",
            status=question.status if question.status in {"pending", "investigating", "answered"} else "pending",
            confidence=question.confidence if question.confidence in {"high", "medium", "low"} else None,
            coverage_status=question.coverage_status,
            coverage=question.coverage,
        )
        for question in research.questions
    ]
    evidence_count = int(
        (
            await session.execute(
                select(func.count()).select_from(EvidenceItem).where(EvidenceItem.research_id == research.id)
            )
        ).scalar_one()
    )
    sources = [source_to_schema(source) for source in accepted_sources(research)]
    result_schema: ResearchResultSchema | None = None
    if research.result:
        try:
            result_schema = ResearchResultSchema.model_validate(research.result)
        except Exception:  # noqa: BLE001 - a malformed synthesis is treated as missing, not hidden as success
            logger.error("Stored synthesis for research %s could not be validated.", research.id)
            result_schema = None
    activities = await recent_activities(session, research.id) if include_activities else []
    reports = list(research.reports or [])
    reports.sort(key=lambda report: report.created_at, reverse=True)
    return ResearchResponse(
        id=research.id,
        title=research.title,
        config=config,
        plan=build_plan_schema(research),
        status=api_status_for(research.status),  # type: ignore[arg-type]
        workflow_status=research.status,
        progress=float(research.progress or 0.0),
        current_stage=research.current_stage,
        created_at=iso_required(research.created_at),
        updated_at=iso_required(research.updated_at),
        completed_at=iso(research.completed_at),
        duration_seconds=round(elapsed_seconds_for(research), 1) if research.status == STATUS_COMPLETED else None,
        questions=questions,
        sources=sources,
        metrics=build_metrics(research, evidence_count=evidence_count),
        result=result_schema,
        report_id=reports[0].id if reports else None,
        findings_approved=bool(research.findings_approved),
        activities=activities,
        error=research.error_message,
        follow_up_notes=list(research.follow_up_notes or []),
    )


class ResearchService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        manager: WorkflowManager,
    ) -> None:
        self.session_factory = session_factory
        self.manager = manager

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------
    async def get_research_response(self, research_id: str) -> ResearchResponse:
        async with self.session_factory() as session:
            research = await load_research(session, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            return await build_research_response(session, research)

    async def list_research(self, *, include_drafts: bool = False, limit: int = 100) -> list[ResearchResponse]:
        async with self.session_factory() as session:
            query = (
                select(Research)
                .options(selectinload(Research.questions), selectinload(Research.sources), selectinload(Research.reports))
                .order_by(Research.created_at.desc())
                .limit(max(1, min(limit, 200)))
            )
            if not include_drafts:
                query = query.where(Research.status != STATUS_AWAITING_PLAN)
            rows = list((await session.execute(query)).scalars().unique())
            return [await build_research_response(session, research) for research in rows]

    async def get_plan(self, research_id: str) -> ResearchPlanSchema:
        async with self.session_factory() as session:
            research = await load_research(session, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            return build_plan_schema(research)

    async def get_findings(self, research_id: str) -> FindingsResponse:
        async with self.session_factory() as session:
            research = await load_research(session, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            result_schema = None
            if research.result:
                try:
                    result_schema = ResearchResultSchema.model_validate(research.result)
                except Exception:  # noqa: BLE001
                    result_schema = None
            evidence_rows = list(
                (await session.execute(select(EvidenceItem).where(EvidenceItem.research_id == research_id))).scalars()
            )
            findings_rows = list(
                (await session.execute(select(ResearchFinding).where(ResearchFinding.research_id == research_id))).scalars()
            )
            claim_rows = list(
                (await session.execute(select(ResearchClaim).where(ResearchClaim.research_id == research_id))).scalars()
            )
            return FindingsResponse(
                research_id=research.id,
                status=api_status_for(research.status),
                workflow_status=research.status,
                findings_approved=bool(research.findings_approved),
                result=result_schema,
                questions=[
                    QuestionFindingsSchema(
                        id=question.id,
                        text=question.question,
                        status=question.status if question.status in {"pending", "investigating", "answered"} else "pending",
                        findings=question.findings,
                        source_ids=list(question.source_ids or []),
                        confidence=question.confidence if question.confidence in {"high", "medium", "low"} else None,
                        coverage_status=question.coverage_status,
                        coverage=question.coverage,
                    )
                    for question in research.questions
                ],
                sources=[source_to_schema(source) for source in accepted_sources(research)],
                evidence=[_evidence_row_schema(row) for row in evidence_rows],
                coverage=[question.coverage for question in research.questions if question.coverage],
                findings=[_finding_row_schema(row) for row in findings_rows],
                claims=[_claim_row_schema(row) for row in claim_rows],
            )

    async def get_evidence(self, research_id: str) -> dict[str, Any]:
        async with self.session_factory() as session:
            research = await load_research(session, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            evidence_rows = list(
                (
                    await session.execute(
                        select(EvidenceItem).where(EvidenceItem.research_id == research_id).order_by(EvidenceItem.created_at.asc())
                    )
                ).scalars()
            )
            findings_rows = list(
                (await session.execute(select(ResearchFinding).where(ResearchFinding.research_id == research_id))).scalars()
            )
            claim_rows = list(
                (await session.execute(select(ResearchClaim).where(ResearchClaim.research_id == research_id))).scalars()
            )
            return {
                "researchId": research.id,
                "evidence": [_evidence_row_schema(row) for row in evidence_rows],
                "coverage": [question.coverage for question in research.questions if question.coverage],
                "findings": [_finding_row_schema(row) for row in findings_rows],
                "claims": [_claim_row_schema(row) for row in claim_rows],
            }

    async def get_sources(self, research_id: str) -> list[SourceDetailSchema]:
        async with self.session_factory() as session:
            research = await load_research(session, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            rows = sorted(
                research.sources,
                key=lambda source: (
                    1 if source.accepted else 0,
                    float(source.relevance_score or 0),
                    float(source.search_score or 0),
                ),
                reverse=True,
            )
            evidence_counts = dict(
                (
                    await session.execute(
                        select(EvidenceItem.source_id, func.count())
                        .where(EvidenceItem.research_id == research_id)
                        .group_by(EvidenceItem.source_id)
                    )
                ).all()
            )
            return [
                source_to_schema(source, detail=True, evidence_count=int(evidence_counts.get(source.id, 0)))
                for source in rows
            ]  # type: ignore[misc]

    # ------------------------------------------------------------------
    # Create + plan
    # ------------------------------------------------------------------
    async def create_research(self, config: ResearchConfigSchema) -> ResearchResponse:
        research_id = new_id("rs")
        now = utcnow()
        async with self.session_factory() as session:
            research = Research(
                id=research_id,
                title=title_from_topic(config.topic),
                original_prompt=config.topic,
                research_objective=config.objectives,
                research_depth=config.depth,
                report_type=config.report_type,
                status=STATUS_AWAITING_PLAN,
                progress=0.0,
                current_stage="requirements",
                config=config.model_dump(by_alias=True),
                plan_meta=None,
                result=None,
                findings_approved=False,
                follow_up_notes=[],
                created_at=now,
                updated_at=now,
            )
            session.add(research)
            await session.commit()

        initial_state: dict[str, Any] = {
            "research_id": research_id,
            "plan": None,
            "approved_plan": False,
            "approved_questions": None,
            "findings_approved": False,
            "additional_rounds": 0,
            "additional_counts": {},
            "coverage_insufficient": [],
            "needs_additional_research": False,
            "error": None,
        }
        try:
            await self.manager.run_planning(research_id, initial_state)
        except Exception as exc:  # noqa: BLE001 - clean up failed pre-plan drafts
            logger.warning("Planning failed for research %s: %s", research_id, exc)
            await self._delete_draft(research_id)
            if isinstance(exc, AppError):
                raise
            raise LLMError(f"Could not generate a research plan: {exc}") from exc

        async with self.session_factory() as session:
            research = await load_research(session, research_id)
            if research is None:
                raise AppError("The research plan could not be created.", status_code=500)
            if research.status == STATUS_FAILED:
                raise LLMError(research.error_message or "The planner did not produce a research plan.")
            return await build_research_response(session, research, include_activities=False)

    async def _delete_draft(self, research_id: str) -> None:
        await self.manager.delete_thread(research_id)
        async with self.session_factory() as session:
            research = await session.get(Research, research_id)
            if research is not None:
                await session.delete(research)
                await session.commit()

    # ------------------------------------------------------------------
    # Plan approval
    # ------------------------------------------------------------------
    async def approve_plan(self, research_id: str, body: ApprovePlanRequest | None) -> ResearchResponse:
        questions_input: list[QuestionInput] | None = body.questions if body else None
        async with self.session_factory() as session:
            research = await load_research(session, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            if research.status in TERMINAL_STATUSES:
                raise ConflictError(f"This research is already {research.status} and can no longer be approved.")
            if research.status != STATUS_AWAITING_PLAN:
                raise ConflictError("The research plan is not awaiting approval.")

            existing = list(research.questions)
            if questions_input is None:
                if not existing:
                    raise BadRequestError("The research plan has no questions to approve.")
                prepared = [
                    {"id": question.id, "text": question.question, "rationale": question.rationale or ""}
                    for question in existing
                ]
            else:
                prepared = [
                    {
                        "id": new_id("q"),
                        "text": " ".join(item.text.split()),
                        "rationale": " ".join(item.rationale.split()),
                    }
                    for item in questions_input
                ]
                if not prepared:
                    raise BadRequestError("Add at least one research question before starting.")

                # Replace the draft plan's questions with the reviewer's approved list.
                research.questions.clear()
                await session.flush()
                for index, item in enumerate(prepared):
                    session.add(
                        ResearchQuestion(
                            id=item["id"],
                            research_id=research_id,
                            question=item["text"],
                            rationale=item["rationale"],
                            status="pending",
                            order_index=index,
                            source_ids=[],
                        )
                    )

            now = utcnow()
            research.status = STATUS_RESEARCHING
            research.progress = 25.0
            research.current_stage = "searching"
            research.plan_approved_at = now
            research.started_at = now
            research.error_message = None
            research.updated_at = now
            await session.commit()

        resume_payload = {"approved": True, "questions": prepared}
        self.manager.start_research(research_id, resume_payload)
        return await self.get_research_response(research_id)

    # ------------------------------------------------------------------
    # Findings approval
    # ------------------------------------------------------------------
    async def approve_findings(self, research_id: str, body: ApproveFindingsRequest | None) -> ResearchResponse:
        if body is not None and body.approved is False:
            raise BadRequestError("Rejecting findings is not supported. Request follow-up research or start a new project instead.")
        async with self.session_factory() as session:
            research = await load_research(session, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            if research.status in {STATUS_FINDINGS_APPROVED, STATUS_COMPLETED} and research.findings_approved:
                return await build_research_response(session, research)
            if research.status in TERMINAL_STATUSES:
                raise ConflictError(f"This research is already {research.status}.")
            if research.status != STATUS_AWAITING_FINDINGS:
                raise ConflictError("Research findings are not awaiting approval.")
            if not research.result:
                raise ConflictError("Research findings are not available yet.")

        await self.manager.approve_findings(research_id, {"approved": True})
        return await self.get_research_response(research_id)

    # ------------------------------------------------------------------
    # Cancellation, deletion, follow-up
    # ------------------------------------------------------------------
    async def cancel_research(self, research_id: str) -> ResearchResponse:
        async with self.session_factory() as session:
            research = await session.get(Research, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            if research.status in TERMINAL_STATUSES:
                raise ConflictError(f"This research is already {research.status}.")
            if research.status == STATUS_COMPLETED:
                raise ConflictError("Completed research cannot be cancelled.")
        await self.manager.cancel(research_id)
        return await self.get_research_response(research_id)

    async def delete_research(self, research_id: str) -> None:
        async with self.session_factory() as session:
            research = await session.get(Research, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            status = research.status
        if status not in TERMINAL_STATUSES:
            try:
                await self.manager.cancel(research_id)
            except NotFoundError:
                pass
        await self.manager.delete_thread(research_id)
        async with self.session_factory() as session:
            research = await session.get(Research, research_id)
            if research is not None:
                await session.delete(research)
                await session.commit()

    async def add_follow_up(self, research_id: str, body: FollowUpRequest) -> FollowUpResponse:
        note = " ".join(body.note.split())
        async with self.session_factory() as session:
            research = await session.get(Research, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            notes = list(research.follow_up_notes or [])
            notes.append({"note": note, "createdAt": iso_required(utcnow())})
            research.follow_up_notes = notes
            research.updated_at = utcnow()
            await session.commit()
        return FollowUpResponse(queued=True, note=note)
