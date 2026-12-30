"""Analytics endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_analytics_service
from app.schemas.analytics import AnalyticsResponse
from app.services.analytics_service import AnalyticsService

router = APIRouter()


@router.get("/analytics", response_model=AnalyticsResponse, summary="Workspace analytics computed from stored research")
async def get_analytics(
    service: AnalyticsService = Depends(get_analytics_service),
) -> AnalyticsResponse:
    return await service.get_analytics()
