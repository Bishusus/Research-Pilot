"""LangGraph workflow construction and checkpointer factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from app.core.config import Settings
from app.graph.edges import route_after_coverage, route_after_findings, route_after_plan
from app.graph.nodes import WorkflowNodes
from app.graph.state import ResearchState, WorkflowDeps


def build_research_graph(deps: WorkflowDeps, checkpointer: BaseCheckpointSaver | None = None) -> Any:
    """Compile the stateful research workflow.

    Nodes are closures over ``deps`` so tests can inject fakes without touching
    the graph topology or checkpoint format.
    """
    nodes = WorkflowNodes(deps)
    builder = StateGraph(ResearchState)

    builder.add_node("plan", nodes.plan)
    builder.add_node("await_plan", nodes.await_plan)
    builder.add_node("execute_research", nodes.execute_research)
    builder.add_node("verify_sources", nodes.verify_sources)
    builder.add_node("evaluate_sources", nodes.evaluate_sources)
    builder.add_node("extract_evidence", nodes.extract_evidence)
    builder.add_node("evaluate_coverage", nodes.evaluate_coverage)
    builder.add_node("additional_research", nodes.additional_research)
    builder.add_node("synthesize", nodes.synthesize)
    builder.add_node("verify_claims", nodes.verify_claims)
    builder.add_node("await_findings", nodes.await_findings)
    builder.add_node("finalize", nodes.finalize)

    builder.add_edge(START, "plan")
    builder.add_edge("plan", "await_plan")
    builder.add_conditional_edges(
        "await_plan",
        route_after_plan,
        {"execute_research": "execute_research", END: END},
    )
    builder.add_edge("execute_research", "verify_sources")
    builder.add_edge("verify_sources", "evaluate_sources")
    builder.add_edge("evaluate_sources", "extract_evidence")
    builder.add_edge("extract_evidence", "evaluate_coverage")
    builder.add_conditional_edges(
        "evaluate_coverage",
        route_after_coverage,
        {"additional_research": "additional_research", "synthesize": "synthesize"},
    )
    builder.add_edge("additional_research", "verify_sources")
    builder.add_edge("synthesize", "verify_claims")
    builder.add_edge("verify_claims", "await_findings")
    builder.add_conditional_edges(
        "await_findings",
        route_after_findings,
        {"finalize": "finalize", END: END},
    )
    builder.add_edge("finalize", END)

    return builder.compile(checkpointer=checkpointer)


@asynccontextmanager
async def open_checkpointer(settings: Settings) -> AsyncIterator[BaseCheckpointSaver]:
    """Open the persistent LangGraph checkpointer.

    PostgreSQL uses AsyncPostgresSaver (durable, resumable across restarts).
    SQLite (tests/local demos) uses the in-memory saver.
    """
    if settings.is_postgres:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

        async with AsyncPostgresSaver.from_conn_string(settings.checkpointer_url) as saver:
            await saver.setup()
            yield saver
    else:
        from langgraph.checkpoint.memory import InMemorySaver

        yield InMemorySaver()
