"""Report retrieval, editing, regeneration and export endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.api.deps import get_report_service
from app.schemas.evidence import ReportEvaluationSchema
from app.schemas.report import (
    ReportSchema,
    ReportUpdateRequest,
    SectionUpdateRequest,
)
from app.services.report_service import ReportService

router = APIRouter()


@router.get("/reports", response_model=list[ReportSchema], summary="List generated reports")
async def list_reports(
    saved: bool | None = Query(default=None),
    project_id: str | None = Query(default=None, alias="projectId"),
    service: ReportService = Depends(get_report_service),
) -> list[ReportSchema]:
    return await service.list_reports(saved=saved, project_id=project_id)


@router.get("/reports/{report_id}", response_model=ReportSchema, summary="Get one report")
async def get_report(
    report_id: str,
    service: ReportService = Depends(get_report_service),
) -> ReportSchema:
    return await service.get_report(report_id)


@router.patch("/reports/{report_id}", response_model=ReportSchema, summary="Update report title or saved flag")
async def update_report(
    report_id: str,
    payload: ReportUpdateRequest,
    service: ReportService = Depends(get_report_service),
) -> ReportSchema:
    return await service.update_report(report_id, payload)


@router.patch(
    "/reports/{report_id}/sections/{section_key}",
    response_model=ReportSchema,
    summary="Save an edited report section",
)
async def update_section(
    report_id: str,
    section_key: str,
    payload: SectionUpdateRequest,
    service: ReportService = Depends(get_report_service),
) -> ReportSchema:
    return await service.update_section(report_id, section_key, payload)


@router.post(
    "/reports/{report_id}/sections/{section_key}/regenerate",
    response_model=ReportSchema,
    summary="Rewrite one report section with the AI writer",
)
async def regenerate_section(
    report_id: str,
    section_key: str,
    service: ReportService = Depends(get_report_service),
) -> ReportSchema:
    return await service.regenerate_section(report_id, section_key)


@router.get(
    "/reports/{report_id}/evaluations",
    response_model=list[ReportEvaluationSchema],
    summary="Get the report quality evaluation history",
)
async def get_report_evaluations(
    report_id: str,
    service: ReportService = Depends(get_report_service),
) -> list[ReportEvaluationSchema]:
    return await service.get_evaluations(report_id)


@router.get("/reports/{report_id}/export/pdf", summary="Download the report as a PDF")
async def export_pdf(
    report_id: str,
    service: ReportService = Depends(get_report_service),
) -> Response:
    data, filename, media_type = await service.export_report(report_id, "pdf")
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/reports/{report_id}/export/docx", summary="Download the report as a DOCX document")
async def export_docx(
    report_id: str,
    service: ReportService = Depends(get_report_service),
) -> Response:
    data, filename, media_type = await service.export_report(report_id, "docx")
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
