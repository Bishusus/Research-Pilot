"""ResearchPilot FastAPI application entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1 import analytics as analytics_router
from app.api.v1 import health as health_router
from app.api.v1 import reports as reports_router
from app.api.v1 import research as research_router
from app.api.v1 import sources as sources_router
from app.core.config import Settings, get_settings
from app.core.errors import AppError, RateLimitError
from app.core.security import SlidingWindowRateLimiter, client_key
from app.database.connection import Database
from app.graph.state import WorkflowDeps
from app.graph.workflow import build_research_graph, open_checkpointer
from app.llm.model import StructuredLLM, create_llm
from app.services.analytics_service import AnalyticsService
from app.services.events import EventBroker
from app.services.progress import ProgressService
from app.services.research_service import ResearchService
from app.services.report_service import ReportService
from app.services.workflow_manager import WorkflowManager
from app.tools.web_scraper import WebScraper
from app.tools.web_search import TavilySearchClient
from app.utils.text import iso_required, utcnow

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    database: Database | None = None,
    checkpointer: Any | None = None,
    llm: StructuredLLM | None = None,
    search: TavilySearchClient | None = None,
    scraper: WebScraper | None = None,
    broker: EventBroker | None = None,
) -> FastAPI:
    """Application factory.

    External dependencies (LLM, search, scraper, checkpointer, database) can be
    replaced for tests without changing production wiring.
    """
    settings = settings or get_settings()
    owns_database = database is None
    database = database or Database(settings)
    broker = broker or EventBroker()
    progress = ProgressService(database.session_factory, broker)
    rate_limiter = SlidingWindowRateLimiter(settings.rate_limit_per_minute)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.auto_create_tables:
            await database.create_all()

        checkpointer_cm: Any | None = None
        active_checkpointer = checkpointer
        if active_checkpointer is None:
            checkpointer_cm = open_checkpointer(settings)
            active_checkpointer = await checkpointer_cm.__aenter__()

        active_llm: StructuredLLM = llm if llm is not None else create_llm(settings)
        active_search: Any = search if search is not None else TavilySearchClient(settings)
        active_scraper: Any = scraper if scraper is not None else WebScraper(settings)

        deps = WorkflowDeps(
            settings=settings,
            session_factory=database.session_factory,
            progress=progress,
            llm=active_llm,
            search=active_search,
            scraper=active_scraper,
        )
        graph = build_research_graph(deps, active_checkpointer)
        manager = WorkflowManager(
            graph=graph,
            progress=progress,
            session_factory=database.session_factory,
            checkpointer=active_checkpointer,
        )
        app.state.manager = manager
        app.state.workflow_deps = deps
        app.state.research_service = ResearchService(database.session_factory, manager)
        app.state.report_service = ReportService(database.session_factory, manager, progress, active_llm, settings)
        app.state.analytics_service = AnalyticsService(database.session_factory)

        if settings.workflow_recover_on_startup:
            try:
                recovered = await manager.recover_pending()
                if recovered["resumed"] or recovered["repaired"]:
                    logger.info(
                        "Workflow recovery resumed %s research task(s) and repaired %s report task(s).",
                        recovered["resumed"],
                        recovered["repaired"],
                    )
            except Exception:  # noqa: BLE001 - keep the API up; health reports DB status
                logger.exception("Workflow recovery failed during startup.")

        try:
            yield
        finally:
            await manager.shutdown()
            for client in (active_search, active_scraper):
                close = getattr(client, "close", None) or getattr(client, "aclose", None)
                if callable(close):
                    try:
                        await close()
                    except Exception:  # noqa: BLE001 - best-effort shutdown
                        logger.warning("Could not close an HTTP client cleanly.", exc_info=True)
            if checkpointer_cm is not None:
                await checkpointer_cm.__aexit__(None, None, None)
            if owns_database:
                await database.dispose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Backend API for ResearchPilot: AI-assisted research planning, real web research, "
            "source screening, evidence synthesis, human review checkpoints, report generation and export."
        ),
        lifespan=lifespan,
        debug=settings.debug,
    )

    app.state.settings = settings
    app.state.database = database
    app.state.broker = broker
    app.state.progress = progress
    app.state.rate_limiter = rate_limiter
    app.state.owns_database = owns_database

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        path = request.url.path
        if (
            request.method != "OPTIONS"
            and path.startswith(settings.api_prefix)
            and not path.endswith("/health")
        ):
            try:
                rate_limiter.check(client_key(request))
            except RateLimitError as exc:
                retry_after = 60
                if isinstance(exc.details, dict):
                    retry_after = int(exc.details.get("retry_after", 60))
                return JSONResponse(
                    status_code=exc.status_code,
                    content={"detail": exc.message, "code": exc.code},
                    headers={"Retry-After": str(retry_after)},
                )
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        content: dict[str, Any] = {"detail": exc.message, "code": exc.code}
        if exc.details is not None:
            content["details"] = exc.details
        headers: dict[str, str] = {}
        if isinstance(exc, RateLimitError) and isinstance(exc.details, dict):
            headers["Retry-After"] = str(exc.details.get("retry_after", 60))
        return JSONResponse(status_code=exc.status_code, content=content, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = exc.errors()
        messages: list[str] = []
        for error in errors:
            location = ".".join(str(part) for part in error.get("loc", ()) if part not in {"body", "query", "path"})
            message = str(error.get("msg", "Invalid value"))
            messages.append(f"{location}: {message}" if location else message)
        detail = "Validation failed: " + "; ".join(messages[:4]) if messages else "Validation failed."
        return JSONResponse(
            status_code=422,
            content={"detail": detail, "code": "validation_error", "errors": jsonable_encoder(errors)},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
        content: dict[str, Any] = {"detail": detail}
        if exc.status_code == 404:
            content["code"] = "not_found"
        return JSONResponse(status_code=exc.status_code, content=content, headers=getattr(exc, "headers", None))

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An unexpected server error occurred. Check the backend logs for details.",
                "code": "internal_error",
            },
        )

    api = settings.api_prefix
    app.include_router(health_router.router, prefix=api, tags=["health"])
    app.include_router(research_router.router, prefix=api, tags=["research"])
    app.include_router(reports_router.router, prefix=api, tags=["reports"])
    app.include_router(sources_router.router, prefix=api, tags=["sources"])
    app.include_router(analytics_router.router, prefix=api, tags=["analytics"])

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {
            "name": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": f"{api}/health",
            "timestamp": iso_required(utcnow()),
        }

    return app


app = create_app()
