"""Background workflow execution, cancellation and recovery."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from langgraph.types import Command
from sqlalchemy import select

from app.core.errors import AppError, NotFoundError
from app.graph.nodes import WorkflowCancelled
from app.models.research import (
    REVIEW_STATUSES,
    STATUS_CANCELLED,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_FINDINGS_APPROVED,
    STATUS_GENERATING_REPORT,
    STATUS_RESEARCHING,
    TERMINAL_STATUSES,
    Research,
)
from app.services.progress import (
    STAGE_INDEX,
    STAGE_SPAN,
    STAGES,
    ProgressService,
    stage_progress,
)
from app.utils.text import utcnow

logger = logging.getLogger(__name__)


class WorkflowManager:
    """Runs LangGraph workflows as background asyncio tasks."""

    def __init__(self, graph: Any, progress: ProgressService, session_factory: Any, checkpointer: Any | None = None) -> None:
        self.graph = graph
        self.progress = progress
        self.session_factory = session_factory
        self.checkpointer = checkpointer
        self._tasks: dict[str, asyncio.Task[Any]] = {}
        self._generation_locks: dict[str, asyncio.Lock] = {}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _config(research_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": research_id}, "recursion_limit": 60}

    def _spawn(self, research_id: str, graph_input: Any) -> asyncio.Task[Any]:
        existing = self._tasks.get(research_id)
        if existing is not None and not existing.done():
            return existing
        task = asyncio.create_task(self._invoke(research_id, graph_input, raise_errors=False))
        self._tasks[research_id] = task

        def _cleanup(done: asyncio.Task[Any]) -> None:
            if self._tasks.get(research_id) is done:
                self._tasks.pop(research_id, None)

        task.add_done_callback(_cleanup)
        return task

    def is_running(self, research_id: str) -> bool:
        task = self._tasks.get(research_id)
        return task is not None and not task.done()

    async def wait(self, research_id: str, timeout: float | None = None) -> None:
        """Wait for the current background task (used by tests and shutdown)."""
        task = self._tasks.get(research_id)
        if task is None:
            return
        if timeout is not None:
            await asyncio.wait_for(asyncio.shield(task), timeout)
        else:
            await asyncio.shield(task)

    def report_lock(self, research_id: str) -> asyncio.Lock:
        lock = self._generation_locks.get(research_id)
        if lock is None:
            lock = asyncio.Lock()
            self._generation_locks[research_id] = lock
        return lock

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    async def run_planning(self, research_id: str, initial_state: dict[str, Any]) -> None:
        """Run from START until the plan-approval interrupt. Raises on failure."""
        try:
            await self.graph.ainvoke(initial_state, self._config(research_id))
        except asyncio.CancelledError:
            raise
        except WorkflowCancelled:
            return
        except Exception as exc:  # noqa: BLE001 - translated and persisted
            await self._mark_failed(research_id, exc)
            raise

    def start_research(self, research_id: str, resume_payload: dict[str, Any]) -> asyncio.Task[Any]:
        """Resume the paused plan checkpoint and run research in the background."""
        return self._spawn(research_id, Command(resume=resume_payload))

    async def approve_findings(self, research_id: str, resume_payload: dict[str, Any]) -> None:
        """Resume the findings checkpoint and finalize the human-review stage."""
        await self._invoke(research_id, Command(resume=resume_payload), raise_errors=True)

    async def _invoke(self, research_id: str, graph_input: Any, *, raise_errors: bool) -> None:
        try:
            await self.graph.ainvoke(graph_input, self._config(research_id))
        except asyncio.CancelledError:
            raise
        except WorkflowCancelled:
            return
        except Exception as exc:  # noqa: BLE001 - never leave a stage silently "in progress"
            await self._mark_failed(research_id, exc)
            if raise_errors:
                if isinstance(exc, AppError):
                    raise
                raise AppError(f"Research workflow failed: {self._describe(exc)}", status_code=500) from exc

    @staticmethod
    def _describe(exc: Exception) -> str:
        if isinstance(exc, AppError):
            return exc.message
        message = " ".join(str(exc).split())
        return (message[:300] + "…") if len(message) > 300 else (message or exc.__class__.__name__)

    async def _mark_failed(self, research_id: str, exc: Exception) -> None:
        message = self._describe(exc)
        logger.error("Research %s failed: %s", research_id, message)
        async with self.session_factory() as session:
            research = await session.get(Research, research_id)
            if research is None:
                return
            if research.status in {STATUS_CANCELLED, STATUS_COMPLETED}:
                return
            progress = float(research.progress or 0.0)
            stage = research.current_stage if research.current_stage in STAGE_INDEX else STAGES[
                min(len(STAGES) - 1, max(0, int(progress // STAGE_SPAN)))
            ]["id"]
            # Planning failures happen before live research; mark the requirements stage failed.
            if research.status == "awaiting_plan_approval" and progress <= 25.0:
                stage = research.current_stage if research.current_stage in {"requirements", "questions"} else "requirements"
        try:
            await self.progress.emit(
                research_id,
                stage=stage,
                progress=progress,
                db_status=STATUS_FAILED,
                event_type="failed",
                activity=(
                    "system",
                    "Research failed",
                    f"The workflow stopped during '{STAGES[STAGE_INDEX[stage]]['title']}': {message}",
                ),
                error=message,
            )
        except Exception:  # noqa: BLE001 - failure reporting must not crash the task callback
            logger.exception("Could not persist failure state for research %s", research_id)

    # ------------------------------------------------------------------
    # Cancellation
    # ------------------------------------------------------------------
    async def cancel(self, research_id: str) -> bool:
        """Cancel a running task and persist the cancelled state. False if terminal."""
        async with self.session_factory() as session:
            research = await session.get(Research, research_id)
            if research is None:
                raise NotFoundError("Research project not found.")
            if research.status in TERMINAL_STATUSES:
                return False
            previous_status = research.status
            progress = float(research.progress or 0.0)
            stage = research.current_stage if research.current_stage in STAGE_INDEX else "requirements"
            if previous_status in REVIEW_STATUSES or progress >= 87.4:
                # Stages 1–7 are already complete; the report stage never completed.
                stage = "report"
            elif previous_status == "awaiting_plan_approval":
                stage = research.current_stage if research.current_stage in STAGE_INDEX else "questions"

        task = self._tasks.get(research_id)
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001 - task is being discarded
                pass

        await self.progress.emit(
            research_id,
            stage=stage,
            progress=progress,
            db_status=STATUS_CANCELLED,
            event_type="cancelled",
            activity=(
                "system",
                "Research cancelled",
                "The workflow stopped before completion. Completed stages and partial activity were kept; no report was generated.",
            ),
        )
        return True

    async def delete_thread(self, research_id: str) -> None:
        if self.checkpointer is None:
            return
        delete = getattr(self.checkpointer, "adelete_thread", None)
        if delete is None:
            return
        try:
            await delete(research_id)
        except Exception:  # noqa: BLE001 - best-effort cleanup
            logger.warning("Could not delete checkpoint thread for %s", research_id, exc_info=True)

    # ------------------------------------------------------------------
    # Startup recovery
    # ------------------------------------------------------------------
    async def recover_pending(self) -> dict[str, int]:
        """Resume interrupted research and repair interrupted report generation.

        - ``researching`` rows are re-invoked from their last LangGraph checkpoint.
        - ``generating_report`` rows without a report return to ``findings_approved``
          so the user can retry report generation.
        - Paused checkpoints (awaiting plan/findings) need no action.
        """
        resumed = 0
        repaired = 0
        async with self.session_factory() as session:
            running_ids = list(
                (await session.execute(select(Research.id).where(Research.status == STATUS_RESEARCHING))).scalars()
            )
            stale_generating = list(
                (
                    await session.execute(
                        select(Research).where(Research.status == STATUS_GENERATING_REPORT)
                    )
                ).scalars()
            )
            for research in stale_generating:
                has_report = any(report.id for report in research.reports)
                if has_report:
                    research.status = STATUS_COMPLETED
                    research.progress = 100.0
                    research.completed_at = research.completed_at or utcnow()
                else:
                    research.status = STATUS_FINDINGS_APPROVED
                    research.progress = stage_progress("synthesizing", 1.0)
                    research.updated_at = utcnow()
                repaired += 1
            await session.commit()

        for research_id in running_ids:
            if not self.is_running(research_id):
                self._spawn(research_id, None)
                resumed += 1
        return {"resumed": resumed, "repaired": repaired}

    async def shutdown(self) -> None:
        """Stop background tasks without changing their persisted status."""
        tasks = [task for task in self._tasks.values() if not task.done()]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
