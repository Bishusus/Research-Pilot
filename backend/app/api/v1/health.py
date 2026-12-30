"""Health check endpoint."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.utils.text import iso_required, utcnow

router = APIRouter()


@router.get("/health", summary="Service health and configuration status")
async def health(request: Request) -> Any:
    settings = request.app.state.settings
    database = request.app.state.database
    db_ok = await database.ping()
    body = {
        "status": "ok" if db_ok else "degraded",
        "version": settings.app_version,
        "environment": settings.app_env,
        "database": "connected" if db_ok else "unavailable",
        "llmConfigured": settings.llm_configured,
        "searchConfigured": settings.search_configured,
        "model": settings.openrouter_model,
        "time": iso_required(utcnow()),
    }
    return JSONResponse(body, status_code=200 if db_ok else 503)
