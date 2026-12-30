"""Analytics computed from persisted research, sources and reports.

No sample or random data is used. With an empty workspace every series is zero
and the dashboard shows an honest empty state.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.report import Report
from app.models.research import STATUS_AWAITING_PLAN, Research
from app.models.source import ResearchSource
from app.schemas.analytics import (
    ActivityPointSchema,
    AnalyticsResponse,
    AnalyticsSummarySchema,
    CategoryPointSchema,
    CompletionPointSchema,
    SourcePointSchema,
)
from app.utils.text import estimate_hours_saved, utcnow

CATEGORY_META: dict[str, tuple[str, str]] = {
    "general": ("General research", "#6366f1"),
    "academic": ("Academic", "#8b5cf6"),
    "technical": ("Technical", "#0ea5e9"),
    "business": ("Business", "#10b981"),
}
COMPLETION_DEPTHS: list[tuple[str, str]] = [
    ("quick", "Quick Overview"),
    ("standard", "Standard"),
    ("comprehensive", "Comprehensive"),
]


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _month_start(value: datetime) -> datetime:
    aware = _aware(value) or utcnow()
    return datetime(aware.year, aware.month, 1, tzinfo=timezone.utc)


def _add_months(value: datetime, delta: int) -> datetime:
    month_index = value.month - 1 + delta
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    return datetime(year, month, 1, tzinfo=timezone.utc)


def _percent_change(current: float, previous: float) -> float:
    """Percent change; returns 0 when there is no prior baseline to compare."""
    if previous <= 0:
        return 0.0
    return round(((current - previous) / previous) * 100.0, 1)


class AnalyticsService:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def get_analytics(self) -> AnalyticsResponse:
        now = utcnow()
        current_month = _month_start(now)
        next_month = _add_months(current_month, 1)
        previous_month = _add_months(current_month, -1)
        months = [_add_months(current_month, offset) for offset in range(-11, 1)]
        bucket_by_key = {(month.year, month.month): index for index, month in enumerate(months)}
        bucket_count = len(months)

        async with self.session_factory() as session:
            researches = list(
                (await session.execute(select(Research).where(Research.status != STATUS_AWAITING_PLAN))).scalars()
            )
            reports = list((await session.execute(select(Report))).scalars())
            source_rows = list(
                (
                    await session.execute(
                        select(
                            ResearchSource.created_at,
                            ResearchSource.accepted,
                        ).join(Research, Research.id == ResearchSource.research_id).where(Research.status != STATUS_AWAITING_PLAN)
                    )
                ).all()
            )

        projects_per_month = [0] * bucket_count
        reports_per_month = [0] * bucket_count
        sources_per_month = [0] * bucket_count
        for research in researches:
            created = _aware(research.created_at)
            if created is not None:
                index = bucket_by_key.get((created.year, created.month))
                if index is not None:
                    projects_per_month[index] += 1
        for report in reports:
            created = _aware(report.created_at)
            if created is not None:
                index = bucket_by_key.get((created.year, created.month))
                if index is not None:
                    reports_per_month[index] += 1

        category_counts: dict[str, int] = defaultdict(int)
        for research in researches:
            report_type = research.report_type if research.report_type in CATEGORY_META else "general"
            category_counts[report_type] += 1

        # Sources and hours in rolling windows.
        accepted_all_time = 0
        accepted_current_90 = 0
        accepted_previous_90 = 0
        sources_this_month = 0
        sources_previous_month = 0
        current_90_start = now - timedelta(days=90)
        previous_90_start = now - timedelta(days=180)
        for row in source_rows:
            created = _aware(row.created_at)
            if created is None:
                continue
            index = bucket_by_key.get((created.year, created.month))
            if index is not None:
                sources_per_month[index] += 1
            if current_month <= created < next_month:
                sources_this_month += 1
            elif previous_month <= created < current_month:
                sources_previous_month += 1
            if row.accepted:
                accepted_all_time += 1
                if created >= current_90_start:
                    accepted_current_90 += 1
                elif previous_90_start <= created < current_90_start:
                    accepted_previous_90 += 1

        reports_this_month = 0
        reports_previous_month = 0
        for report in reports:
            created = _aware(report.created_at)
            if created is None:
                continue
            if current_month <= created < next_month:
                reports_this_month += 1
            elif previous_month <= created < current_month:
                reports_previous_month += 1

        # Completion time: completed research with a measured duration.
        completion_values: dict[str, list[float]] = defaultdict(list)
        for research in researches:
            if research.status != "completed" or research.duration_seconds is None:
                continue
            minutes = max(0.0, float(research.duration_seconds) / 60.0)
            completion_values[research.research_depth].append(minutes)
        completion = [
            CompletionPointSchema(
                type=label,
                minutes=round(sum(values) / len(values), 1),
            )
            for depth, label in COMPLETION_DEPTHS
            if (values := completion_values.get(depth))
        ]

        current_window: list[float] = []
        previous_window: list[float] = []
        for research in researches:
            if research.status != "completed" or research.duration_seconds is None:
                continue
            finished = _aware(research.completed_at) or _aware(research.updated_at) or _aware(research.created_at)
            if finished is None:
                continue
            minutes = max(0.0, float(research.duration_seconds) / 60.0)
            if finished >= current_90_start:
                current_window.append(minutes)
            elif previous_90_start <= finished < current_90_start:
                previous_window.append(minutes)
        average_minutes = round(sum(current_window) / len(current_window), 1) if current_window else 0.0
        previous_average = round(sum(previous_window) / len(previous_window), 1) if previous_window else 0.0
        average_change = _percent_change(average_minutes, previous_average) if current_window and previous_window else 0.0

        # The frontend donut expects percentage shares (values that sum to 100).
        raw_categories = [
            {"name": label, "count": category_counts[key], "color": color}
            for key, (label, color) in CATEGORY_META.items()
            if category_counts.get(key, 0) > 0
        ]
        raw_categories.sort(key=lambda item: item["count"], reverse=True)
        categories: list[CategoryPointSchema] = []
        if raw_categories:
            total_projects = sum(item["count"] for item in raw_categories)
            percentages = [int(round(item["count"] * 100 / total_projects)) for item in raw_categories]
            # Put any rounding remainder on the largest share so the total is exactly 100.
            percentages[0] += 100 - sum(percentages)
            categories = [
                CategoryPointSchema(name=item["name"], value=percent, color=item["color"])
                for item, percent in zip(raw_categories, percentages, strict=True)
            ]

        summary = AnalyticsSummarySchema(
            average_minutes=average_minutes,
            average_change=average_change,
            reports_this_month=reports_this_month,
            reports_change=_percent_change(reports_this_month, reports_previous_month),
            sources_this_month=sources_this_month,
            sources_change=_percent_change(sources_this_month, sources_previous_month),
            hours_saved=estimate_hours_saved(accepted_all_time),
            hours_saved_change=_percent_change(accepted_current_90, accepted_previous_90),
        )

        return AnalyticsResponse(
            activity=[
                ActivityPointSchema(month=month.strftime("%b"), projects=projects_per_month[index], reports=reports_per_month[index])
                for index, month in enumerate(months)
            ],
            sources=[
                SourcePointSchema(month=month.strftime("%b"), sources=sources_per_month[index])
                for index, month in enumerate(months)
            ],
            categories=categories,
            completion=completion,
            summary=summary,
        )
