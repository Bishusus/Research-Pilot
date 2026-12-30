"""Report generation, editing, regeneration and export orchestration."""

from __future__ import annotations

import logging
import math
from collections import Counter
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.agents.quality import ReportQualityEvaluator
from app.agents.verifier import is_unusable_page
from app.agents.references import (
    build_reference_summary,
    cited_source_ids,
    extract_doi,
    find_duplicate_sources,
)
from app.agents.writer import SECTION_TITLES, WriterAgent, validate_report_draft
from app.core.config import Settings, get_settings
from app.core.errors import AppError, BadRequestError, ConflictError, LLMError, NotFoundError, WorkflowError
from app.graph.report_workflow import ReportWorkflowDeps, build_report_graph
from app.llm.model import StructuredLLM
from app.models.evidence import EvidenceItem, ReportEvaluation, ResearchClaim
from app.models.report import Report, ReportSection
from app.models.research import (
    STATUS_CANCELLED,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_FINDINGS_APPROVED,
    STATUS_GENERATING_REPORT,
    Research,
)
from app.schemas.evidence import ReportEvaluationSchema
from app.schemas.planning import ResearchConfigSchema
from app.schemas.report import (
    ReportDraft,
    ReportSchema,
    ReportSectionSchema,
    ReportUpdateRequest,
    SectionUpdateRequest,
)
from app.services.export_service import ExportContext, build_docx, build_pdf
from app.services.progress import STAGE_INDEX, STAGES, ProgressService, stage_progress
from app.services.research_service import accepted_sources, build_plan_schema, load_research
from app.services.workflow_manager import WorkflowManager
from app.utils.ids import new_id
from app.utils.text import CITATION_PATTERN, ensure_utc, iso, iso_required, sanitize_citations, utcnow

logger = logging.getLogger(__name__)

EXPORT_MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _collect_finding_source_ids(result: dict[str, Any], claims: list[dict[str, Any]]) -> set[str]:
    ids: set[str] = set()
    for key in ("findings", "keyDiscoveries", "statistics", "contradictions"):
        for item in result.get(key) or []:
            ids.update(str(value) for value in (item.get("sourceIds") or item.get("source_ids") or []))
    for item in result.get("questionFindings") or []:
        ids.update(str(value) for value in (item.get("supportingSourceIds") or item.get("supporting_source_ids") or []))
    for claim in claims or []:
        ids.update(str(value) for value in (claim.get("sourceIds") or claim.get("source_ids") or []))
    return ids


def count_words(sections: list[ReportSection]) -> int:
    words = 0
    for section in sections:
        for paragraph in list(section.content or []) + list(section.bullets or []):
            words += len(str(paragraph).split())
    return words


def _reading_time(word_count: int) -> int:
    return max(1, int(math.ceil(word_count / 200))) if word_count else 1


def report_to_schema(report: Report) -> ReportSchema:
    ordered = sorted(report.sections, key=lambda section: section.section_order)
    sections = [
        ReportSectionSchema(
            id=section.section_key,
            title=section.heading,
            content=list(section.content or []),
            bullets=list(section.bullets) if section.bullets else None,
        )
        for section in ordered
    ]
    word_count = int(report.word_count or 0)
    evaluation_schema: ReportEvaluationSchema | None = None
    if report.evaluation:
        try:
            evaluation_schema = ReportEvaluationSchema.model_validate(report.evaluation)
        except Exception:  # noqa: BLE001 - malformed evaluation is not hidden as a pass
            logger.error("Stored evaluation for report %s could not be validated.", report.id)
    return ReportSchema(
        id=report.id,
        project_id=report.research_id,
        title=report.title,
        subtitle=report.subtitle or "",
        created_at=iso_required(report.created_at),
        updated_at=iso_required(report.updated_at),
        saved=bool(report.saved),
        sections=sections,
        reference_ids=list(report.reference_ids or []),
        word_count=word_count,
        reading_time_minutes=_reading_time(word_count),
        version=int(report.version or 1),
        evaluation=evaluation_schema,
        evaluation_history=_evaluation_history_schema(report),
        reference_summary=dict((report.content or {}).get("referenceSummary") or {}),
        revision_count=int(report.revision_count or 0),
    )


def _evaluation_history_schema(report: Report) -> list[ReportEvaluationSchema]:
    content = report.content or {}
    history = content.get("evaluationHistory")
    if not isinstance(history, list) or not history:
        history = [content.get("evaluation")] if isinstance(content.get("evaluation"), dict) else []
    parsed: list[ReportEvaluationSchema] = []
    for item in history:
        if not isinstance(item, dict):
            continue
        try:
            parsed.append(ReportEvaluationSchema.model_validate(item))
        except Exception:  # noqa: BLE001 - skip malformed historical attempt
            logger.warning("Skipped a malformed evaluation history entry for report %s", report.id)
    return parsed


def references_from_report(report: Report) -> list[dict[str, Any]]:
    content = report.content or {}
    refs = content.get("references")
    if isinstance(refs, list) and refs:
        cleaned: list[dict[str, Any]] = []
        for index, ref in enumerate(refs, start=1):
            if not isinstance(ref, dict):
                continue
            cleaned.append(
                {
                    "number": index,
                    "id": str(ref.get("id") or ""),
                    "title": str(ref.get("title") or "Untitled source"),
                    "url": str(ref.get("url") or ""),
                    "domain": str(ref.get("domain") or ""),
                    "author": ref.get("author"),
                    "publishedAt": ref.get("publishedAt"),
                    "snippet": ref.get("snippet") or "",
                    "credibilityScore": ref.get("credibilityScore"),
                    "credibilityLevel": ref.get("credibilityLevel"),
                    "publisher": ref.get("publisher"),
                    "doi": ref.get("doi"),
                    "retrievedAt": ref.get("retrievedAt"),
                    "sourceType": ref.get("sourceType"),
                    "verificationStatus": ref.get("verificationStatus"),
                    "citationCount": ref.get("citationCount"),
                }
            )
        if cleaned:
            return cleaned
    # Fallback: minimal entries from reference IDs if the snapshot is missing.
    return [
        {
            "number": index,
            "id": source_id,
            "title": f"Source {source_id}",
            "url": "",
            "domain": "",
            "author": None,
            "publishedAt": None,
            "snippet": "",
        }
        for index, source_id in enumerate(report.reference_ids or [], start=1)
    ]


def export_context_for(report: Report, research: Research) -> ExportContext:
    config = ResearchConfigSchema.model_validate(research.config)
    schema = report_to_schema(report)
    return ExportContext(
        report=schema,
        references=references_from_report(report),
        topic=config.topic,
        report_type=config.report_type,
        depth=config.depth,
        target_audience=config.target_audience,
        generated_at=iso_required(report.created_at),
    )


def safe_filename(title: str, extension: str) -> str:
    slug = "".join(char.lower() if char.isalnum() else "-" for char in title).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    slug = (slug or "research-report")[:70].strip("-") or "research-report"
    return f"{slug}.{extension}"


class ReportService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        manager: WorkflowManager,
        progress: ProgressService,
        llm: StructuredLLM,
        settings: Settings | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.manager = manager
        self.progress = progress
        self.settings = settings or get_settings()
        self.writer = WriterAgent(llm)
        self.quality = ReportQualityEvaluator(llm)

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    async def _report_row(self, session: AsyncSession, report_id: str) -> Report | None:
        result = await session.execute(
            select(Report).options(selectinload(Report.sections)).where(Report.id == report_id)
        )
        return result.scalar_one_or_none()

    async def get_report(self, report_id: str) -> ReportSchema:
        async with self.session_factory() as session:
            report = await self._report_row(session, report_id)
            if report is None:
                raise NotFoundError("Report not found.")
            return report_to_schema(report)

    async def list_reports(self, *, saved: bool | None = None, project_id: str | None = None) -> list[ReportSchema]:
        async with self.session_factory() as session:
            query = select(Report).options(selectinload(Report.sections)).order_by(Report.updated_at.desc())
            if saved is not None:
                query = query.where(Report.saved.is_(saved))
            if project_id:
                query = query.where(Report.research_id == project_id)
            rows = list((await session.execute(query)).scalars().unique())
            return [report_to_schema(report) for report in rows]

    async def get_report_for_research(self, research_id: str) -> ReportSchema:
        async with self.session_factory() as session:
            research = await load_research(session, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            if not research.reports:
                raise NotFoundError("No report has been generated for this research yet.")
            report = await self._report_row(session, research.reports[0].id)
            if report is None:
                raise NotFoundError("Report not found.")
            return report_to_schema(report)

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------
    async def generate_report(self, research_id: str) -> ReportSchema:
        """Generate the final report from approved findings. Idempotent when complete."""
        lock = self.manager.report_lock(research_id)
        if lock.locked():
            raise ConflictError("Report generation is already in progress for this research.")
        async with lock:
            # ---- Validate state and collect approved findings + references ----
            async with self.session_factory() as session:
                research = await load_research(session, research_id)
                if research is None:
                    raise NotFoundError("Research project not found.")
                existing_reports = sorted(research.reports, key=lambda item: item.created_at, reverse=True)
                if existing_reports and research.status == STATUS_COMPLETED:
                    report = await self._report_row(session, existing_reports[0].id)
                    if report is not None:
                        return report_to_schema(report)
                if research.status == STATUS_GENERATING_REPORT:
                    raise ConflictError("Report generation is already in progress for this research.")
                if research.status in {STATUS_CANCELLED, STATUS_FAILED}:
                    raise ConflictError(f"This research is {research.status} and cannot generate a report.")
                if research.status != STATUS_FINDINGS_APPROVED:
                    if research.status == "awaiting_findings_approval":
                        raise ConflictError("Approve the research findings before generating the report.")
                    raise ConflictError("Findings must be approved before a report can be generated.")
                if not research.result:
                    raise ConflictError("Approved findings are not available. Re-run the research workflow.")
                config = ResearchConfigSchema.model_validate(research.config)
                plan_payload = build_plan_schema(research).model_dump(by_alias=True, exclude={"config"})
                result_payload = dict(research.result)
                accepted = accepted_sources(research)
                # Never cite pages that are browser challenge or error pages, even if accepted earlier.
                sources = [
                    source
                    for source in accepted
                    if not is_unusable_page(source.title, source.extracted_content)
                    and "browser challenge" not in str((source.verification or {}).get("notes") or "").lower()
                ]
                if not sources:
                    raise ConflictError("No accepted sources are available to cite in the report.")
                evidence_rows = list(
                    (
                        await session.execute(
                            select(EvidenceItem)
                            .where(EvidenceItem.research_id == research_id)
                            .order_by(EvidenceItem.created_at.asc())
                        )
                    ).scalars()
                )
                evidence_by_source: dict[str, list[dict[str, Any]]] = {}
                evidence_source_ids: set[str] = set()
                for row in evidence_rows:
                    evidence_source_ids.add(row.source_id)
                    evidence_by_source.setdefault(row.source_id, []).append(
                        {
                            "evidenceId": row.id,
                            "claim": row.claim,
                            "supporting_text": row.supporting_text,
                            "evidence_type": row.evidence_type,
                            "numerical_value": row.numerical_value,
                            "unit": row.unit,
                            "population_or_sample": row.population_or_sample,
                            "sample_size": row.sample_size,
                            "comparison_group": row.comparison_group,
                            "methodology": row.methodology,
                            "limitations": row.limitations,
                            "publication_date": iso(row.publication_date),
                            "confidence": row.confidence,
                        }
                    )
                references = [
                    {
                        "number": index,
                        "id": source.id,
                        "title": source.title,
                        "url": source.url,
                        "domain": source.domain,
                        "author": source.author,
                        "publishedAt": iso(source.published_date),
                        "retrievedAt": iso(source.created_at),
                        "publisher": (source.verification or {}).get("verified_publisher"),
                        "doi": extract_doi(source.url),
                        "sourceType": source.source_type,
                        "verificationStatus": source.verification_status,
                        "snippet": source.snippet,
                        "extractedContent": source.extracted_content,
                        "credibilityScore": (source.credibility_assessment or {}).get("credibility_score"),
                        "credibilityLevel": (source.credibility_assessment or {}).get("credibility_level"),
                        "sourceClass": (source.credibility_assessment or {}).get("source_class"),
                        "evidence": evidence_by_source.get(source.id, []),
                    }
                    for index, source in enumerate(sources, start=1)
                ]
                source_rows = [
                    {
                        "id": source.id,
                        "title": source.title,
                        "url": source.url,
                        "accepted": bool(source.accepted),
                        "verificationStatus": source.verification_status,
                        "verification": source.verification or {},
                    }
                    for source in research.sources
                ]
                duplicate_groups = find_duplicate_sources(source_rows)
                claim_rows = list(
                    (
                        await session.execute(
                            select(ResearchClaim)
                            .where(ResearchClaim.research_id == research_id)
                            .order_by(ResearchClaim.created_at.asc())
                        )
                    ).scalars()
                )
                claims = [
                    {
                        "claimId": row.id,
                        "claimText": row.claim_text,
                        "evidenceIds": list(row.evidence_ids or []),
                        "sourceIds": list(row.source_ids or []),
                        "confidence": row.confidence,
                        "verificationStatus": row.verification_status,
                        "questionId": row.question_id,
                        "limitations": row.limitations or "",
                    }
                    for row in claim_rows
                ]
                evidence_count = len(evidence_rows)

                verification_counts = Counter(
                    (source.verification or {}).get("status") or source.verification_status for source in research.sources
                )
                coverage_counts = Counter(question.coverage_status or "unknown" for question in research.questions)
                additional_rounds = max(
                    [int(metadata.get("additional_round") or 0) for source in research.sources for metadata in [source.source_metadata or {}]]
                    + [int((question.coverage or {}).get("additionalSearches") or 0) for question in research.questions]
                    + [0]
                )
                workflow_context = {
                    "performed": [
                        f"Generated {len(research.questions)} research questions from the brief; the human reviewer approved the plan before research started.",
                        f"Ran question-driven web search for each approved research question using the requested publication date filter ({config.date_range}) and preferred source types ({', '.join(config.source_types)}); collected {len(research.sources)} candidate source(s) and removed duplicate URLs and repeated titles.",
                        f"Verified source accessibility and readable page content; {verification_counts.get('verified', 0)} source(s) verified, "
                        f"{verification_counts.get('partially_verified', 0)} partially verified and {verification_counts.get('unverified', 0)} unverified. "
                        "Missing title, author or publication date was recorded as unavailable.",
                        f"Screened sources for relevance, recency, methodological transparency, authority, independence, evidence quality and conflicts of interest; {len(sources)} source(s) accepted.",
                        f"Extracted {evidence_count} grounded evidence item(s) with source, question, value, unit, sample and limitation context where available.",
                        f"Evaluated coverage for each research question: {dict(coverage_counts)}. Ran {additional_rounds} additional search round(s) only for questions with insufficient evidence.",
                        "Synthesized evidence-backed findings, contradictions and claims, then verified each claim against stored evidence and accepted sources.",
                        "Performed programmatic citation, structure and numerical traceability checks plus an automated quality evaluation before saving this report.",
                    ]
                }
                research.status = STATUS_GENERATING_REPORT
                research.current_stage = "report"
                research.progress = stage_progress("report", 0.1)
                research.error_message = None
                research.updated_at = utcnow()
                await session.commit()

            await self.progress.emit(
                research_id,
                stage="report",
                progress=stage_progress("report", 0.12),
                db_status=STATUS_GENERATING_REPORT,
                event_type="status",
                activity=(
                    "system",
                    "Generating report",
                    f"Drafting the {config.report_type} report from {len(references)} accepted sources and the approved findings for {config.target_audience}.",
                ),
            )

            try:
                report_graph = build_report_graph(
                    ReportWorkflowDeps(
                        config=config,
                        writer=self.writer,
                        evaluator=self.quality,
                        plan=plan_payload,
                        result=result_payload,
                        references=references,
                        claims=claims,
                        workflow_context=workflow_context,
                        max_revisions=self.settings.report_max_revisions,
                        threshold=self.settings.report_quality_threshold,
                    )
                )
                final_state = await report_graph.ainvoke(
                    {
                        "research_id": research_id,
                        "draft": None,
                        "validation": None,
                        "evaluation": None,
                        "evaluation_history": [],
                        "attempt": 0,
                        "passed": False,
                        "critical_failures": [],
                    }
                )
            except Exception as exc:  # noqa: BLE001 - restore retryable state and surface the error
                await self._mark_generation_failed(research_id, exc)
                if isinstance(exc, AppError):
                    raise
                raise WorkflowError(f"Report generation failed: {exc}") from exc

            critical_failures = list(final_state.get("critical_failures") or [])
            evaluation = dict(final_state.get("evaluation") or {})
            evaluation_history = list(final_state.get("evaluation_history") or [])
            attempt_count = int(final_state.get("attempt") or 1)
            final_references = list(final_state.get("references") or references)
            unused_references = list(final_state.get("unused_references") or [])
            if critical_failures or not final_state.get("draft"):
                message = (
                    f"The report failed critical validation after {attempt_count} attempt(s): "
                    + "; ".join(critical_failures or ["no valid draft was produced"])
                )
                error = LLMError(message + " The approved findings are unchanged; you can retry.")
                await self._mark_generation_failed(research_id, error)
                raise error
            try:
                draft = ReportDraft.model_validate(final_state["draft"])
                validation = validate_report_draft(draft, len(final_references))
            except Exception as exc:  # noqa: BLE001 - never save an invalid draft
                await self._mark_generation_failed(research_id, exc)
                if isinstance(exc, AppError):
                    raise
                raise WorkflowError(f"The evaluated report draft could not be saved: {exc}") from exc

            citation_counts: Counter[int] = Counter()
            for item in validation.sections:
                for text in list(item["content"]) + list(item.get("bullets") or []):
                    citation_counts.update(int(match.group(1)) for match in CITATION_PATTERN.finditer(str(text)))
            unused_with_reason = [
                {
                    "id": ref.get("id"),
                    "title": ref.get("title"),
                    "url": ref.get("url"),
                    "number": ref.get("number"),
                    "reason": "Accepted and available for the writer, but the final report does not cite this source.",
                }
                for ref in unused_references
            ]
            finding_source_ids = _collect_finding_source_ids(result_payload, claims)
            reference_summary = build_reference_summary(
                sources=source_rows,
                evidence_source_ids=evidence_source_ids,
                finding_source_ids=finding_source_ids,
                cited_source_ids=[str(ref["id"]) for ref in final_references],
                duplicate_groups=duplicate_groups[1],
                unused=unused_with_reason,
            )

            try:
                report_id = new_id("rep")
                now = utcnow()
                async with self.session_factory() as session:
                    research = await load_research(session, research_id)
                    if research is None:
                        raise NotFoundError("Research project not found.")
                    # Replace any partial/inconsistent previous report rows.
                    for old_report in list(research.reports):
                        await session.delete(old_report)
                    await session.flush()

                    sections_data = validation.sections
                    word_count = sum(
                        len(str(paragraph).split())
                        for item in sections_data
                        for paragraph in list(item["content"]) + list(item.get("bullets") or [])
                    )
                    snapshot_references = [
                        {
                            "number": index,
                            "id": ref["id"],
                            "title": ref["title"],
                            "url": ref["url"],
                            "domain": ref["domain"],
                            "author": ref.get("author"),
                            "publishedAt": ref.get("publishedAt"),
                            "retrievedAt": ref.get("retrievedAt"),
                            "publisher": ref.get("publisher"),
                            "doi": ref.get("doi"),
                            "sourceType": ref.get("sourceType"),
                            "verificationStatus": ref.get("verificationStatus"),
                            "snippet": ref.get("snippet") or "",
                            "credibilityScore": ref.get("credibilityScore"),
                            "credibilityLevel": ref.get("credibilityLevel"),
                            "sourceClass": ref.get("sourceClass"),
                            "citationCount": int(citation_counts.get(index, 0)),
                        }
                        for index, ref in enumerate(final_references, start=1)
                    ]
                    history_with_time = [{**item, "created_at": iso_required(now)} for item in evaluation_history]
                    final_evaluation = history_with_time[-1] if history_with_time else {**evaluation, "created_at": iso_required(now)}
                    report = Report(
                        id=report_id,
                        research_id=research_id,
                        title=draft.title.strip() or research.title,
                        subtitle=draft.subtitle.strip(),
                        executive_summary="\n\n".join(sections_data[0]["content"]),
                        content={
                            "generatedAt": iso_required(now),
                            "references": snapshot_references,
                            "referenceSummary": reference_summary,
                            "inlineCitationCount": validation.citation_count,
                            "invalidCitationsRemoved": validation.invalid_citations_removed,
                            "sectionOrder": [item["section_key"] for item in sections_data],
                            "evaluation": final_evaluation,
                            "evaluationHistory": history_with_time,
                            "revisionCount": max(0, attempt_count - 1),
                        },
                        status="completed",
                        saved=False,
                        version=1,
                        word_count=word_count,
                        reference_ids=[ref["id"] for ref in final_references],
                        evaluation=final_evaluation,
                        revision_count=max(0, attempt_count - 1),
                    )
                    for item in sections_data:
                        report.sections.append(
                            ReportSection(
                                id=new_id("sec"),
                                section_key=item["section_key"],
                                heading=item["heading"],
                                content=list(item["content"]),
                                bullets=list(item["bullets"]) if item.get("bullets") else None,
                                section_order=item["section_order"],
                            )
                        )
                    session.add(report)
                    await session.flush()
                    for item in evaluation_history:
                        scores = {
                            key: float(value)
                            for key, value in item.items()
                            if key.endswith("_score") and key != "overall_score" and isinstance(value, (int, float))
                        }
                        session.add(
                            ReportEvaluation(
                                id=new_id("eval"),
                                report_id=report_id,
                                research_id=research_id,
                                attempt=int(item.get("attempt") or 1),
                                passed=bool(item.get("passed")),
                                overall_score=float(item.get("overall_score") or 0),
                                scores=scores,
                                identified_issues=list(item.get("identified_issues") or []),
                                improvement_suggestions=list(item.get("improvement_suggestions") or []),
                                critical_failures=list(item.get("critical_failures") or []),
                                strengths=list(item.get("strengths") or []),
                                weaknesses=list(item.get("weaknesses") or []),
                                findings=dict(item.get("findings") or {}),
                                dimension_details=list(item.get("dimension_details") or []),
                                revision_priority=list(item.get("revision_priority") or []),
                                deterministic_checks=dict(item.get("deterministic_checks") or {}),
                                evaluator=str(item.get("evaluator") or "deterministic+llm"),
                            )
                        )

                    research = await load_research(session, research_id)
                    if research is None:
                        raise NotFoundError("Research project not found.")
                    research.status = STATUS_COMPLETED
                    research.findings_approved = True
                    research.progress = 100.0
                    research.current_stage = "report"
                    research.error_message = None
                    research.completed_at = now
                    started_at = ensure_utc(research.started_at) or ensure_utc(research.created_at) or now
                    research.duration_seconds = max(0.0, (now - started_at).total_seconds())
                    research.updated_at = now
                    await session.commit()
            except Exception as exc:  # noqa: BLE001 - never leave the project stuck in "generating"
                await self._mark_generation_failed(research_id, exc)
                if isinstance(exc, AppError):
                    raise
                raise WorkflowError(f"Could not save the generated report: {exc}") from exc

            try:
                await self.progress.emit(
                    research_id,
                    stage="report",
                    progress=100.0,
                    db_status=STATUS_COMPLETED,
                    event_type="completed",
                    activity=(
                        "system",
                        "Report ready",
                        f"Generated a {len(validation.sections)}-section report with {validation.citation_count} inline citations from {len(final_references)} cited sources. "
                        f"{len(unused_with_reason)} accepted source(s) were not cited and are excluded from the reference list. "
                        f"Quality evaluation: {evaluation.get('overall_score', 0)}/100 after {attempt_count} attempt(s); "
                        f"{len(evaluation.get('identified_issues') or [])} issue(s) remain documented.",
                    ),
                )
            except Exception:  # noqa: BLE001 - the report is committed; do not fail the request on notification
                logger.exception("Could not emit report completion event for %s", research_id)

            async with self.session_factory() as session:
                report = await self._report_row(session, report_id)
                if report is None:
                    raise WorkflowError("The report was saved but could not be reloaded.")
                return report_to_schema(report)

    async def _mark_generation_failed(self, research_id: str, exc: Exception) -> None:
        message = exc.message if isinstance(exc, AppError) else " ".join(str(exc).split())[:400]
        message = message or "Report generation failed."
        logger.error("Report generation failed for research %s: %s", research_id, message)
        try:
            async with self.session_factory() as session:
                research = await session.get(Research, research_id)
                if research is not None and research.status == STATUS_GENERATING_REPORT:
                    research.status = STATUS_FINDINGS_APPROVED
                    research.current_stage = "report"
                    research.error_message = message
                    research.updated_at = utcnow()
                    await session.commit()
            await self.progress.emit(
                research_id,
                stage="report",
                progress=stage_progress("report", 0.12),
                db_status=STATUS_FINDINGS_APPROVED,
                event_type="failed",
                activity=(
                    "system",
                    "Report generation failed",
                    f"{message} The approved findings are unchanged; you can retry report generation.",
                ),
                error=message,
            )
        except Exception:  # noqa: BLE001 - best-effort state repair
            logger.exception("Could not restore retryable state for research %s", research_id)

    # ------------------------------------------------------------------
    # Edits
    # ------------------------------------------------------------------
    async def update_report(self, report_id: str, body: ReportUpdateRequest) -> ReportSchema:
        async with self.session_factory() as session:
            report = await self._report_row(session, report_id)
            if report is None:
                raise NotFoundError("Report not found.")
            changed = False
            if body.saved is not None:
                report.saved = bool(body.saved)
                changed = True
            if body.title is not None:
                new_title = " ".join(body.title.split())
                if new_title != report.title:
                    report.title = new_title
                    changed = True
            if changed:
                report.updated_at = utcnow()
                await session.commit()
            return report_to_schema(report)

    async def update_section(self, report_id: str, section_key: str, body: SectionUpdateRequest) -> ReportSchema:
        if section_key not in SECTION_TITLES:
            raise NotFoundError("Report section not found.")
        async with self.session_factory() as session:
            report = await self._report_row(session, report_id)
            if report is None:
                raise NotFoundError("Report not found.")
            section = next((item for item in report.sections if item.section_key == section_key), None)
            if section is None:
                raise NotFoundError("Report section not found.")
            max_ref = len(report.reference_ids or [])
            paragraphs: list[str] = []
            for raw in body.content:
                cleaned = sanitize_citations(" ".join(raw.split()), max_ref)
                if cleaned:
                    paragraphs.append(cleaned)
            bullets: list[str] = []
            for raw in body.bullets or []:
                cleaned = sanitize_citations(" ".join(raw.split()), max_ref)
                if cleaned:
                    bullets.append(cleaned)
            if not paragraphs:
                raise BadRequestError("Section content cannot be empty after removing invalid citations.")
            section.content = paragraphs
            section.bullets = bullets or None
            report.word_count = count_words(list(report.sections))
            report.version = int(report.version or 1) + 1
            report.updated_at = utcnow()
            await session.commit()
            return report_to_schema(report)

    async def regenerate_section(self, report_id: str, section_key: str) -> ReportSchema:
        if section_key not in SECTION_TITLES:
            raise NotFoundError("Report section not found.")
        async with self.session_factory() as session:
            report = await self._report_row(session, report_id)
            if report is None:
                raise NotFoundError("Report not found.")
            section = next((item for item in report.sections if item.section_key == section_key), None)
            if section is None:
                raise NotFoundError("Report section not found.")
            research = await session.get(Research, report.research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            if not research.result:
                raise ConflictError("Approved findings are not available, so this section cannot be rewritten.")
            config = ResearchConfigSchema.model_validate(research.config)
            references = references_from_report(report)
            report_title = report.title
            section_id = section.id
            current_content = list(section.content or [])
            current_bullets = list(section.bullets or [])
            result_payload = dict(research.result)
            claim_rows = list(
                (
                    await session.execute(
                        select(ResearchClaim).where(ResearchClaim.research_id == report.research_id)
                    )
                ).scalars()
            )
            claims = [
                {
                    "claimId": row.id,
                    "claimText": row.claim_text,
                    "evidenceIds": list(row.evidence_ids or []),
                    "sourceIds": list(row.source_ids or []),
                    "verificationStatus": row.verification_status,
                }
                for row in claim_rows
            ]

        try:
            paragraphs, bullets = await self.writer.regenerate_section(
                config=config,
                report_title=report_title,
                section_key=section_key,
                current_content=current_content,
                bullets=current_bullets,
                result=result_payload,
                references=references,
                claims=claims,
            )
        except AppError:
            raise
        except Exception as exc:  # noqa: BLE001 - leave existing section unchanged
            raise LLMError(f"Could not rewrite the section: {exc}") from exc

        async with self.session_factory() as session:
            report = await self._report_row(session, report_id)
            if report is None:
                raise NotFoundError("Report not found.")
            section = next((item for item in report.sections if item.id == section_id), None)
            if section is None:
                raise NotFoundError("Report section not found.")
            section.content = paragraphs
            section.bullets = bullets or None
            report.word_count = count_words(list(report.sections))
            report.version = int(report.version or 1) + 1
            report.updated_at = utcnow()
            await session.commit()
            return report_to_schema(report)

    # ------------------------------------------------------------------
    # Exports
    # ------------------------------------------------------------------
    async def export_report(self, report_id: str, fmt: str) -> tuple[bytes, str, str]:
        if fmt not in EXPORT_MEDIA_TYPES:
            raise BadRequestError("Unsupported export format. Use 'pdf' or 'docx'.")
        async with self.session_factory() as session:
            report = await self._report_row(session, report_id)
            if report is None:
                raise NotFoundError("Report not found.")
            research = await load_research(session, report.research_id, with_sources=False, with_questions=False)
            if research is None:
                raise NotFoundError("Research project not found.")
            context = export_context_for(report, research)
        data = build_pdf(context) if fmt == "pdf" else build_docx(context)
        filename = safe_filename(context.report.title, fmt)
        return data, filename, EXPORT_MEDIA_TYPES[fmt]

    async def report_exists(self, report_id: str) -> bool:
        async with self.session_factory() as session:
            return await self._report_row(session, report_id) is not None

    async def get_evaluations(self, report_id: str) -> list[ReportEvaluationSchema]:
        """Return every stored evaluation attempt for a report, oldest first."""
        async with self.session_factory() as session:
            if await self._report_row(session, report_id) is None:
                raise NotFoundError("Report not found.")
            rows = list(
                (
                    await session.execute(
                        select(ReportEvaluation)
                        .where(ReportEvaluation.report_id == report_id)
                        .order_by(ReportEvaluation.attempt.asc())
                    )
                ).scalars()
            )
            evaluations: list[ReportEvaluationSchema] = []
            for row in rows:
                payload = {
                    "evaluation_id": row.id,
                    "overall_score": row.overall_score,
                    **(row.scores or {}),
                    "identified_issues": list(row.identified_issues or []),
                    "improvement_suggestions": list(row.improvement_suggestions or []),
                    "critical_failures": list(row.critical_failures or []),
                    "strengths": list(row.strengths or []),
                    "weaknesses": list(row.weaknesses or []),
                    "findings": dict(row.findings or {}),
                    "dimension_details": list(row.dimension_details or []),
                    "revision_priority": list(row.revision_priority or []),
                    "deterministic_checks": dict(row.deterministic_checks or {}),
                    "passed": bool(row.passed),
                    "attempt": int(row.attempt or 1),
                    "evaluator": row.evaluator,
                    "created_at": iso(row.created_at),
                }
                evaluations.append(ReportEvaluationSchema.model_validate(payload))
            return evaluations


__all__ = [
    "EXPORT_MEDIA_TYPES",
    "ReportService",
    "export_context_for",
    "report_to_schema",
    "safe_filename",
]
