"""Research project, planning, findings, progress and follow-up endpoints."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Body, Depends, Header, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.api.deps import get_research_service
from app.core.errors import NotFoundError
from app.models.research import (
    REVIEW_STATUSES,
    STATUS_AWAITING_PLAN,
    TERMINAL_STATUSES,
    Research,
)
from app.schemas.planning import ApprovePlanRequest, ResearchPlanSchema, ResearchRequest
from app.schemas.report import ReportSchema
from app.schemas.research import (
    ApproveFindingsRequest,
    FollowUpRequest,
    FollowUpResponse,
    ResearchResponse,
)
from app.schemas.evidence import EvidenceListResponse
from app.schemas.source import FindingsResponse, SourceDetailSchema
from app.services.research_service import ResearchService
from app.services.research_service import source_to_schema
from app.services.research_service import load_research

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/research",
    response_model=ResearchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a research project and generate its plan",
)
async def create_research(
    payload: ResearchRequest,
    service: ResearchService = Depends(get_research_service),
) -> ResearchResponse:
    return await service.create_research(payload)


@router.get("/research", response_model=list[ResearchResponse], summary="List research projects")
async def list_research(
    limit: int = Query(default=100, ge=1, le=200),
    service: ResearchService = Depends(get_research_service),
) -> list[ResearchResponse]:
    return await service.list_research(limit=limit)


@router.get("/research/{research_id}", response_model=ResearchResponse, summary="Get a research project")
async def get_research(
    research_id: str,
    service: ResearchService = Depends(get_research_service),
) -> ResearchResponse:
    return await service.get_research_response(research_id)


@router.delete(
    "/research/{research_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a research project and its artifacts",
)
async def delete_research(
    research_id: str,
    service: ResearchService = Depends(get_research_service),
) -> Response:
    await service.delete_research(research_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/research/{research_id}/plan", response_model=ResearchPlanSchema, summary="Get the research plan")
async def get_plan(
    research_id: str,
    service: ResearchService = Depends(get_research_service),
) -> ResearchPlanSchema:
    return await service.get_plan(research_id)


@router.post(
    "/research/{research_id}/approve-plan",
    response_model=ResearchResponse,
    summary="Approve the research plan and start web research",
)
async def approve_plan(
    research_id: str,
    payload: ApprovePlanRequest | None = Body(default=None),
    service: ResearchService = Depends(get_research_service),
) -> ResearchResponse:
    return await service.approve_plan(research_id, payload)


@router.get("/research/{research_id}/sources", response_model=list[SourceDetailSchema], summary="List all collected sources, accepted and filtered")
async def list_sources(
    research_id: str,
    service: ResearchService = Depends(get_research_service),
) -> list[SourceDetailSchema]:
    return await service.get_sources(research_id)


@router.get(
    "/research/{research_id}/evidence",
    response_model=EvidenceListResponse,
    summary="List extracted evidence, coverage, findings and claims",
)
async def list_evidence(
    research_id: str,
    service: ResearchService = Depends(get_research_service),
) -> EvidenceListResponse:
    return EvidenceListResponse.model_validate(await service.get_evidence(research_id))


@router.get("/research/{research_id}/findings", response_model=FindingsResponse, summary="Get synthesized findings for human review")
async def get_findings(
    research_id: str,
    service: ResearchService = Depends(get_research_service),
) -> FindingsResponse:
    return await service.get_findings(research_id)


@router.post(
    "/research/{research_id}/approve-findings",
    response_model=ResearchResponse,
    summary="Approve findings and unlock report generation",
)
async def approve_findings(
    research_id: str,
    payload: ApproveFindingsRequest | None = Body(default=None),
    service: ResearchService = Depends(get_research_service),
) -> ResearchResponse:
    body = payload or ApproveFindingsRequest(approved=True)
    return await service.approve_findings(research_id, body)


@router.post(
    "/research/{research_id}/generate-report",
    response_model=ReportSchema,
    summary="Generate the final report from approved findings",
)
async def generate_report(
    research_id: str,
    request: Request,
) -> ReportSchema:
    service = request.app.state.report_service
    return await service.generate_report(research_id)


@router.post("/research/{research_id}/cancel", response_model=ResearchResponse, summary="Cancel an unfinished research project")
async def cancel_research(
    research_id: str,
    service: ResearchService = Depends(get_research_service),
) -> ResearchResponse:
    return await service.cancel_research(research_id)


@router.post("/research/{research_id}/follow-up", response_model=FollowUpResponse, summary="Attach a follow-up research note")
async def follow_up(
    research_id: str,
    payload: FollowUpRequest,
    service: ResearchService = Depends(get_research_service),
) -> FollowUpResponse:
    return await service.add_follow_up(research_id, payload)


# ----------------------------------------------------------------------
# Server-Sent Events
# ----------------------------------------------------------------------
def _stream_closes(db_status: str | None) -> bool:
    if not db_status:
        return False
    return db_status in TERMINAL_STATUSES or db_status in REVIEW_STATUSES or db_status == STATUS_AWAITING_PLAN


def _sse(event: str, event_id: int | None, payload: dict[str, Any]) -> str:
    lines: list[str] = []
    if event_id is not None:
        lines.append(f"id: {event_id}")
    lines.append(f"event: {event}")
    lines.append("data: " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return "\n".join(lines) + "\n\n"


def _parse_last_event_id(header_value: str | None, query_value: int | None) -> int | None:
    if query_value is not None and query_value >= 0:
        return query_value
    if not header_value:
        return None
    try:
        value = int(header_value.strip())
    except ValueError:
        return None
    return value if value >= 0 else None


@router.get(
    "/research/{research_id}/events",
    summary="Stream live research progress (Server-Sent Events)",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}}},
)
async def research_events(
    research_id: str,
    request: Request,
    last_event_id_header: str | None = Header(default=None, alias="Last-Event-ID"),
    last_event_id_query: int | None = Query(default=None, alias="lastEventId", ge=0),
) -> StreamingResponse:
    state = request.app.state
    progress = state.progress
    broker = state.broker
    session_factory = state.database.session_factory
    settings = state.settings

    async with session_factory() as session:
        exists = await session.get(Research, research_id)
        if exists is None:
            raise NotFoundError("Research project not found.")

    client_last_id = _parse_last_event_id(last_event_id_header, last_event_id_query)

    async def event_stream() -> AsyncIterator[str]:
        queue = broker.subscribe(research_id)
        try:
            async with session_factory() as session:
                snapshot = await progress.snapshot(session, research_id)
                if snapshot is None:
                    return
                research = await session.get(Research, research_id)
                current_status = research.status if research is not None else None
                replay_from = client_last_id if client_last_id is not None else int(snapshot.get("lastEventId") or 0)
                pending = await progress.events_after(session, research_id, replay_from) if replay_from >= 0 else []

            snapshot_id = snapshot.get("lastEventId")
            yield _sse("snapshot", int(snapshot_id) if snapshot_id is not None else 0, snapshot)
            last_sent = int(snapshot_id or 0) if client_last_id is None else int(client_last_id)

            latest_status = current_status
            for event_id, payload in pending:
                if event_id <= last_sent:
                    continue
                yield _sse("progress", event_id, payload)
                last_sent = event_id
                latest_status = payload.get("workflowStatus") or latest_status
            if pending:
                # If replay included newer state than the snapshot, prefer the replay state.
                latest_status = pending[-1][1].get("workflowStatus") or latest_status

            if _stream_closes(latest_status):
                return

            while True:
                if await request.is_disconnected():
                    break
                try:
                    event_id, payload = await asyncio.wait_for(queue.get(), timeout=settings.sse_keepalive_seconds)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                if event_id <= last_sent:
                    continue
                last_sent = event_id
                yield _sse("progress", event_id, payload)
                if _stream_closes(payload.get("workflowStatus")):
                    break
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - client stream ends; log for diagnosis
            logger.exception("SSE stream failed for research %s", research_id)
        finally:
            broker.unsubscribe(research_id, queue)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
