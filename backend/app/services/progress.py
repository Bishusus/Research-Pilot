"""Workflow stage definitions and persisted progress event emission."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.security import sanitize_text
from app.models.research import (
    STATUS_AWAITING_FINDINGS,
    STATUS_AWAITING_PLAN,
    STATUS_CANCELLED,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_FINDINGS_APPROVED,
    STATUS_GENERATING_REPORT,
    STATUS_RESEARCHING,
    Research,
    ResearchEvent,
    ResearchQuestion,
)
from app.models.source import ResearchSource
from app.services.events import EventBroker
from app.utils.ids import new_id
from app.utils.text import iso, iso_required, utcnow

# Stage ids and order match the frontend's WORKFLOW_STAGES.
STAGES: list[dict[str, str]] = [
    {
        "id": "requirements",
        "title": "Understanding Research Requirements",
        "description": "Parsing your brief, audience and constraints.",
    },
    {
        "id": "questions",
        "title": "Generating Research Questions",
        "description": "Turning the brief into answerable sub-questions.",
    },
    {
        "id": "searching",
        "title": "Searching Web Sources",
        "description": "Running targeted queries across trusted sources.",
    },
    {
        "id": "collecting",
        "title": "Collecting Evidence",
        "description": "Extracting claims, figures and supporting context.",
    },
    {
        "id": "evaluating",
        "title": "Evaluating Sources",
        "description": "Scoring credibility, recency and relevance.",
    },
    {
        "id": "analyzing",
        "title": "Analyzing Findings",
        "description": "Comparing evidence and surfacing patterns.",
    },
    {
        "id": "synthesizing",
        "title": "Synthesizing Research",
        "description": "Building a coherent, balanced narrative.",
    },
    {
        "id": "report",
        "title": "Generating Report",
        "description": "Structuring sections and linking citations.",
    },
]

STAGE_INDEX = {stage["id"]: index for index, stage in enumerate(STAGES)}
STAGE_SPAN = 100.0 / len(STAGES)
REVIEW_STATUSES_DB = {STATUS_AWAITING_FINDINGS, STATUS_FINDINGS_APPROVED, STATUS_GENERATING_REPORT}
TERMINAL_DB_STATUSES = {STATUS_COMPLETED, STATUS_CANCELLED, STATUS_FAILED}

API_STATUS_BY_DB = {
    STATUS_AWAITING_PLAN: "in_progress",
    STATUS_RESEARCHING: "in_progress",
    STATUS_AWAITING_FINDINGS: "awaiting_review",
    STATUS_FINDINGS_APPROVED: "awaiting_review",
    STATUS_GENERATING_REPORT: "awaiting_review",
    STATUS_COMPLETED: "completed",
    STATUS_CANCELLED: "cancelled",
    STATUS_FAILED: "failed",
}


def api_status_for(db_status: str) -> str:
    return API_STATUS_BY_DB.get(db_status, "in_progress")


def stage_progress(stage: str, fraction: float) -> float:
    """Map progress inside a stage (0..1) to overall progress (0..100)."""
    index = STAGE_INDEX.get(stage, 0)
    bounded = max(0.0, min(1.0, fraction))
    return round(min(100.0, (index + bounded) * STAGE_SPAN), 2)


def stage_states_for(stage: str, db_status: str, progress: float) -> list[dict[str, str]]:
    states = [
        {"id": item["id"], "title": item["title"], "description": item["description"], "status": "pending"}
        for item in STAGES
    ]
    index = STAGE_INDEX.get(stage, 0)

    if db_status == STATUS_COMPLETED:
        for item in states:
            item["status"] = "completed"
        return states

    if db_status in {STATUS_CANCELLED, STATUS_FAILED}:
        fallback_index = min(len(STAGES) - 1, max(0, int(progress // STAGE_SPAN)))
        failed_index = index if stage in STAGE_INDEX else fallback_index
        for position, item in enumerate(states):
            if position < failed_index:
                item["status"] = "completed"
            elif position == failed_index:
                item["status"] = "failed"
        return states

    if db_status in REVIEW_STATUSES_DB:
        for position, item in enumerate(states):
            if position <= 6:
                item["status"] = "completed"
        if db_status == STATUS_GENERATING_REPORT:
            states[7]["status"] = "in_progress"
        return states

    if db_status == STATUS_AWAITING_PLAN:
        states[0]["status"] = "completed"
        states[1]["status"] = "completed"
        return states

    # Actively researching: earlier stages complete, current stage in progress.
    current = min(max(index, 0), len(STAGES) - 1)
    for position, item in enumerate(states):
        if position < current:
            item["status"] = "completed"
        elif position == current:
            item["status"] = "in_progress"
    return states


def current_stage_title(stage: str, db_status: str) -> str:
    index = min(STAGE_INDEX.get(stage, 0), len(STAGES) - 1)
    if db_status == STATUS_COMPLETED:
        return "Research complete — ready for review"
    if db_status == STATUS_CANCELLED:
        return "Research stopped before completion"
    if db_status == STATUS_FAILED:
        return "Research failed before completion"
    if db_status == STATUS_AWAITING_FINDINGS:
        return "Findings ready for review — awaiting your approval"
    if db_status == STATUS_FINDINGS_APPROVED:
        return "Findings approved — ready to generate report"
    if db_status == STATUS_GENERATING_REPORT:
        return "Generating report — structuring sections and linking citations"
    if db_status == STATUS_AWAITING_PLAN:
        return "Research plan ready for review"
    return STAGES[index]["title"]


def _result_extra_evidence(result: dict[str, Any] | None) -> int:
    if not result:
        return 0
    return (
        len(result.get("keyDiscoveries") or [])
        + len(result.get("statistics") or [])
        + len(result.get("contradictions") or [])
    )


async def collect_counts(session: AsyncSession, research_id: str, result: dict[str, Any] | None) -> dict[str, int]:
    sources_discovered = int(
        (await session.execute(select(func.count()).select_from(ResearchSource).where(ResearchSource.research_id == research_id))).scalar_one()
    )
    sources_accepted = int(
        (
            await session.execute(
                select(func.count())
                .select_from(ResearchSource)
                .where(ResearchSource.research_id == research_id, ResearchSource.accepted.is_(True))
            )
        ).scalar_one()
    )
    accepted_with_text = int(
        (
            await session.execute(
                select(func.count())
                .select_from(ResearchSource)
                .where(
                    ResearchSource.research_id == research_id,
                    ResearchSource.accepted.is_(True),
                    func.length(ResearchSource.extracted_content) > 0,
                )
            )
        ).scalar_one()
    )
    questions_total = int(
        (await session.execute(select(func.count()).select_from(ResearchQuestion).where(ResearchQuestion.research_id == research_id))).scalar_one()
    )
    questions_completed = int(
        (
            await session.execute(
                select(func.count())
                .select_from(ResearchQuestion)
                .where(ResearchQuestion.research_id == research_id, ResearchQuestion.status == "answered")
            )
        ).scalar_one()
    )
    extra = _result_extra_evidence(result)
    return {
        "sources_discovered": sources_discovered,
        "sources_accepted": sources_accepted,
        "questions_total": questions_total,
        "questions_completed": questions_completed,
        "evidence_collected": accepted_with_text + extra if sources_accepted else extra,
    }


def _elapsed_seconds(research: Research, db_status: str) -> int:
    now = utcnow()

    def _delta(start: datetime | None) -> int:
        if not start:
            return 0
        aware = start if start.tzinfo else start.replace(tzinfo=now.tzinfo)
        return max(0, int((now - aware).total_seconds()))

    if db_status == STATUS_COMPLETED and research.duration_seconds is not None:
        return int(research.duration_seconds)
    if research.started_at:
        return _delta(research.started_at)
    if research.plan_approved_at:
        return _delta(research.plan_approved_at)
    return 0


def _derive_stage(research: Research) -> str:
    if research.current_stage in STAGE_INDEX:
        return research.current_stage
    if research.status in {STATUS_GENERATING_REPORT, STATUS_COMPLETED}:
        return "report"
    if research.status in {STATUS_AWAITING_FINDINGS, STATUS_FINDINGS_APPROVED}:
        return "synthesizing"
    index = min(len(STAGES) - 1, max(0, int((research.progress or 0) // STAGE_SPAN)))
    return STAGES[index]["id"]


def build_payload(
    research: Research,
    *,
    counts: dict[str, int],
    stage: str,
    progress: float,
    db_status: str,
    activity: dict[str, Any] | None,
    event_type: str = "progress",
    error: str | None = None,
) -> dict[str, Any]:
    stage_index = STAGE_INDEX.get(stage, 0)
    states = stage_states_for(stage, db_status, progress)
    stage_status = states[stage_index]["status"] if stage in STAGE_INDEX else "pending"
    payload: dict[str, Any] = {
        "researchId": research.id,
        "eventType": event_type,
        "stage": stage,
        "stageTitle": STAGES[stage_index]["title"] if stage in STAGE_INDEX else "Research",
        "stageIndex": stage_index,
        "stageStatus": stage_status,
        "progress": round(max(0.0, min(100.0, progress)), 2),
        "status": api_status_for(db_status),
        "workflowStatus": db_status,
        "currentStageTitle": current_stage_title(stage, db_status),
        "findingsApproved": bool(research.findings_approved),
        "sourcesDiscovered": int(counts.get("sources_discovered", 0)),
        "sourcesAccepted": int(counts.get("sources_accepted", 0)),
        "questionsCompleted": int(counts.get("questions_completed", 0)),
        "questionsTotal": int(counts.get("questions_total", 0)),
        "evidenceCollected": int(counts.get("evidence_collected", 0)),
        "elapsedSeconds": _elapsed_seconds(research, db_status),
        "stageStates": states,
        "activity": activity,
        "error": error if error is not None else research.error_message,
    }
    return payload


def make_activity(activity_type: str, title: str, detail: str) -> dict[str, Any]:
    return {
        "id": new_id("evt"),
        "type": activity_type if activity_type in {"search", "source", "question", "evidence", "analysis", "system"} else "system",
        "title": sanitize_text(title, 220),
        "detail": sanitize_text(detail, 600),
        "timestamp": iso_required(utcnow()),
    }


class ProgressService:
    """Persists progress snapshots and pushes them to SSE subscribers."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession], broker: EventBroker) -> None:
        self.session_factory = session_factory
        self.broker = broker

    async def emit(
        self,
        research_id: str,
        *,
        stage: str,
        progress: float,
        db_status: str | None = None,
        event_type: str = "progress",
        activity: tuple[str, str, str] | None = None,
        counts_override: dict[str, int] | None = None,
        error: str | None = None,
        touch_fields: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        """Update research progress, append a persisted event and notify subscribers."""
        async with self.session_factory() as session:
            research = await session.get(Research, research_id)
            if research is None:
                return None
            previous_stage = research.current_stage
            if db_status is not None:
                research.status = db_status
            # Keep a sensible stage label for paused/review states.
            if research.status in {STATUS_AWAITING_FINDINGS, STATUS_FINDINGS_APPROVED}:
                research.current_stage = "synthesizing"
            elif research.status in {STATUS_GENERATING_REPORT, STATUS_COMPLETED}:
                research.current_stage = "report"
            elif research.status == STATUS_AWAITING_PLAN:
                research.current_stage = "questions"
            elif stage in STAGE_INDEX:
                research.current_stage = stage
            elif previous_stage:
                research.current_stage = previous_stage
            research.progress = round(max(0.0, min(100.0, progress)), 2)
            research.updated_at = utcnow()
            if error is not None:
                research.error_message = error
            for key, value in (touch_fields or {}).items():
                setattr(research, key, value)
            await session.flush()

            counts = await collect_counts(session, research_id, research.result)
            if counts_override:
                counts.update({key: int(value) for key, value in counts_override.items() if value is not None})
            effective_stage = _derive_stage(research)
            effective_status = research.status
            effective_progress = research.progress
            activity_item = make_activity(*activity) if activity else None
            payload = build_payload(
                research,
                counts=counts,
                stage=effective_stage,
                progress=effective_progress,
                db_status=effective_status,
                activity=activity_item,
                event_type=event_type,
                error=error,
            )
            event = ResearchEvent(
                research_id=research_id,
                event_type=event_type,
                status=effective_status,
                stage=effective_stage,
                progress=effective_progress,
                payload=payload,
            )
            session.add(event)
            await session.commit()
            await session.refresh(event)
            event_id = event.id

        await self.broker.publish(research_id, event_id, payload)
        return payload

    async def snapshot(self, session: AsyncSession, research_id: str) -> dict[str, Any] | None:
        """Build a full snapshot including recent activity, for SSE connect/reconnect."""
        research = await session.get(Research, research_id)
        if research is None:
            return None
        counts = await collect_counts(session, research_id, research.result)
        recent = list(
            (
                await session.execute(
                    select(ResearchEvent)
                    .where(ResearchEvent.research_id == research_id)
                    .order_by(ResearchEvent.id.desc())
                    .limit(80)
                )
            ).scalars()
        )
        activities: list[dict[str, Any]] = []
        for event in reversed(recent):
            activity = (event.payload or {}).get("activity")
            if isinstance(activity, dict):
                activities.append(activity)
        stage = _derive_stage(research)
        payload = build_payload(
            research,
            counts=counts,
            stage=stage,
            progress=research.progress or 0.0,
            db_status=research.status,
            activity=None,
            event_type="snapshot",
        )
        payload["activities"] = activities
        payload["lastEventId"] = recent[0].id if recent else None
        return payload

    async def events_after(self, session: AsyncSession, research_id: str, last_event_id: int) -> list[tuple[int, dict[str, Any]]]:
        rows = (
            await session.execute(
                select(ResearchEvent)
                .where(ResearchEvent.research_id == research_id, ResearchEvent.id > last_event_id)
                .order_by(ResearchEvent.id.asc())
                .limit(500)
            )
        ).scalars()
        return [(row.id, dict(row.payload or {})) for row in rows]

    async def latest_event_id(self, session: AsyncSession, research_id: str) -> int | None:
        value = (
            await session.execute(select(func.max(ResearchEvent.id)).where(ResearchEvent.research_id == research_id))
        ).scalar_one_or_none()
        return int(value) if value is not None else None
