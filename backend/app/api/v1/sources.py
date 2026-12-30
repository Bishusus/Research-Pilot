"""Single-source detail endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import func, select

from app.core.errors import NotFoundError
from app.models.evidence import EvidenceItem
from app.models.source import ResearchSource
from app.schemas.source import SourceDetailSchema
from app.services.research_service import source_to_schema

router = APIRouter()


@router.get("/sources/{source_id}", response_model=SourceDetailSchema, summary="Get source detail and screening assessment")
async def get_source(source_id: str, request: Request) -> SourceDetailSchema:
    session_factory = request.app.state.database.session_factory
    async with session_factory() as session:
        source = await session.get(ResearchSource, source_id)
        if source is None:
            raise NotFoundError("Source not found.")
        evidence_count = int(
            (
                await session.execute(
                    select(func.count()).select_from(EvidenceItem).where(EvidenceItem.source_id == source_id)
                )
            ).scalar_one()
        )
        return source_to_schema(source, detail=True, evidence_count=evidence_count)  # type: ignore[return-value]
