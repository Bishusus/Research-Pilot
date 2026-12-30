"""LangGraph workflow for report generation, quality evaluation and bounded revision.

The graph receives a fixed evidence base (plan, validated synthesis, claims and
references) and never performs new research. Revision is bounded by
``max_revisions`` so a failing draft cannot loop forever.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.quality import ReportQualityEvaluator
from app.agents.references import prune_unused_references
from app.agents.writer import ReportValidation, WriterAgent, validate_report_draft
from app.schemas.planning import ResearchConfigSchema
from app.schemas.report import ReportDraft


class ReportState(TypedDict, total=False):
    research_id: str
    draft: dict[str, Any] | None
    validation: dict[str, Any] | None
    references: list[dict[str, Any]] | None
    unused_references: list[dict[str, Any]] | None
    evaluation: dict[str, Any] | None
    evaluation_history: list[dict[str, Any]]
    attempt: int
    passed: bool
    critical_failures: list[str]


@dataclass
class ReportWorkflowDeps:
    config: ResearchConfigSchema
    writer: WriterAgent
    evaluator: ReportQualityEvaluator
    plan: dict[str, Any]
    result: dict[str, Any]
    references: list[dict[str, Any]]
    claims: list[dict[str, Any]] = field(default_factory=list)
    workflow_context: dict[str, Any] = field(default_factory=dict)
    max_revisions: int = 2
    threshold: float = 65.0


def route_after_report_evaluation(state: ReportState, *, max_attempts: int) -> str:
    """Stop when the report passes or the revision budget is spent."""
    if state.get("passed"):
        return END
    if int(state.get("attempt") or 1) >= max_attempts:
        return END
    return "generate_report"


def build_report_graph(deps: ReportWorkflowDeps) -> Any:
    max_attempts = 1 + max(0, int(deps.max_revisions))

    async def generate_report(state: ReportState) -> ReportState:
        previous = ReportDraft.model_validate(state["draft"]) if state.get("draft") else None
        if previous is None:
            draft, validation = await deps.writer.generate_report(
                deps.config,
                deps.plan,
                deps.result,
                deps.references,
                deps.claims,
                deps.workflow_context,
            )
            attempt = 1
        else:
            draft, validation = await deps.writer.revise_report(
                config=deps.config,
                plan=deps.plan,
                result=deps.result,
                references=deps.references,
                claims=deps.claims,
                previous_draft=previous,
                evaluation=state.get("evaluation") or {},
                workflow_context=deps.workflow_context,
            )
            attempt = int(state.get("attempt") or 1) + 1
        # Keep only cited references and renumber citations consistently before evaluation.
        draft, active_references, unused_references, _mapping = prune_unused_references(draft, deps.references)
        if active_references and len(active_references) != len(deps.references):
            validation = validate_report_draft(draft, len(active_references))
        elif active_references and active_references != deps.references:
            validation = validate_report_draft(draft, len(active_references))
        return {
            "draft": draft.model_dump(by_alias=True),
            "references": active_references,
            "unused_references": unused_references,
            "validation": {
                "citation_count": validation.citation_count,
                "invalid_citations_removed": validation.invalid_citations_removed,
                "section_keys": [item["section_key"] for item in validation.sections],
            },
            "attempt": attempt,
        }

    async def evaluate_report(state: ReportState) -> ReportState:
        draft = ReportDraft.model_validate(state["draft"])
        attempt = int(state.get("attempt") or 1)
        active_references = state.get("references") or deps.references
        outcome = await deps.evaluator.evaluate(
            deps.config,
            draft,
            active_references,
            deps.result,
            deps.claims,
            attempt=attempt,
            threshold=deps.threshold,
        )
        history = list(state.get("evaluation_history") or [])
        history.append(outcome.evaluation)
        return {
            "evaluation": outcome.evaluation,
            "evaluation_history": history,
            "passed": outcome.passed,
            "critical_failures": outcome.critical_failures,
        }

    builder = StateGraph(ReportState)
    builder.add_node("generate_report", generate_report)
    builder.add_node("evaluate_report", evaluate_report)
    builder.add_edge(START, "generate_report")
    builder.add_edge("generate_report", "evaluate_report")
    builder.add_conditional_edges(
        "evaluate_report",
        lambda state: route_after_report_evaluation(state, max_attempts=max_attempts),
        {"generate_report": "generate_report", END: END},
    )
    return builder.compile()


__all__ = ["ReportState", "ReportWorkflowDeps", "build_report_graph", "route_after_report_evaluation"]
