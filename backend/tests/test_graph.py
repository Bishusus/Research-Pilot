"""LangGraph state transition, checkpointing and resume tests."""

from __future__ import annotations

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END
from langgraph.types import Command
from sqlalchemy import func, select

from app.graph.edges import route_after_findings, route_after_plan
from app.graph.workflow import build_research_graph
from app.models.report import Report
from app.models.research import Research, ResearchQuestion
from app.models.source import ResearchSource
from app.schemas.planning import ResearchConfigSchema
from app.utils.ids import new_id
from tests.conftest import VALID_BRIEF


def test_routes_only_continue_after_human_approval() -> None:
    assert route_after_plan({"research_id": "rs", "approved_plan": True}) == "execute_research"
    assert route_after_plan({"research_id": "rs", "approved_plan": False}) == END
    assert route_after_findings({"research_id": "rs", "findings_approved": True}) == "finalize"
    assert route_after_findings({"research_id": "rs", "findings_approved": False}) == END


async def _seed_research(env) -> str:
    config = ResearchConfigSchema.model_validate(VALID_BRIEF)
    research_id = new_id("rs")
    async with env.app.state.database.session_factory() as session:
        session.add(
            Research(
                id=research_id,
                title="Graph transition test",
                original_prompt=config.topic,
                research_objective=config.objectives,
                research_depth=config.depth,
                report_type=config.report_type,
                status="awaiting_plan_approval",
                progress=0.0,
                current_stage="requirements",
                config=config.model_dump(by_alias=True),
                follow_up_notes=[],
            )
        )
        await session.commit()
    return research_id


async def _snapshot(env, research_id: str):
    async with env.app.state.database.session_factory() as session:
        research = await session.get(Research, research_id)
        question_count = (
            await session.execute(select(func.count()).select_from(ResearchQuestion).where(ResearchQuestion.research_id == research_id))
        ).scalar_one()
        source_count = (
            await session.execute(select(func.count()).select_from(ResearchSource).where(ResearchSource.research_id == research_id))
        ).scalar_one()
        accepted_count = (
            await session.execute(
                select(func.count())
                .select_from(ResearchSource)
                .where(ResearchSource.research_id == research_id, ResearchSource.accepted.is_(True))
            )
        ).scalar_one()
        report_count = (
            await session.execute(select(func.count()).select_from(Report).where(Report.research_id == research_id))
        ).scalar_one()
        assert research is not None
        return {
            "status": research.status,
            "progress": research.progress,
            "result": research.result,
            "findings_approved": research.findings_approved,
            "question_count": question_count,
            "source_count": source_count,
            "accepted_count": accepted_count,
            "report_count": report_count,
            "error": research.error_message,
        }


async def test_graph_pauses_at_plan_then_findings_then_finalizes(env) -> None:
    research_id = await _seed_research(env)
    checkpointer = InMemorySaver()
    deps = env.app.state.workflow_deps
    graph = build_research_graph(deps, checkpointer)
    config = {"configurable": {"thread_id": research_id}}

    # --- Stage 1: planning pauses at await_plan and does not research ---
    await graph.ainvoke(
        {
            "research_id": research_id,
            "plan": None,
            "approved_plan": False,
            "approved_questions": None,
            "findings_approved": False,
            "error": None,
        },
        config,
    )
    graph_state = await graph.aget_state(config)
    assert graph_state.next == ("await_plan",)
    assert graph_state.interrupts and graph_state.interrupts[0].value["type"] == "plan_approval"
    snap = await _snapshot(env, research_id)
    assert snap["status"] == "awaiting_plan_approval"
    assert snap["question_count"] == 3
    assert snap["source_count"] == 0
    assert snap["result"] is None
    assert env.search.calls == 0
    assert env.llm.calls == ["PlanDraft"]

    # --- Stage 2–4: approving the plan runs research and pauses at findings review ---
    await graph.ainvoke(Command(resume={"approved": True}), config)
    graph_state = await graph.aget_state(config)
    assert graph_state.next == ("await_findings",)
    assert graph_state.interrupts and graph_state.interrupts[0].value["type"] == "findings_approval"
    snap = await _snapshot(env, research_id)
    assert snap["status"] == "awaiting_findings_approval"
    assert snap["source_count"] > 0
    assert snap["accepted_count"] > 0
    assert snap["report_count"] == 0
    assert snap["result"] is not None
    assert len(snap["result"]["questionFindings"]) == 3
    assert len(snap["result"]["statistics"]) == 1
    assert env.search.calls == 3  # one search per approved question
    assert "SynthesisDraft" in env.llm.calls
    assert "ReportDraft" not in env.llm.calls
    async with env.app.state.database.session_factory() as session:
        answered = (
            await session.execute(select(ResearchQuestion).where(ResearchQuestion.research_id == research_id))
        ).scalars().all()
        assert all(question.status == "answered" for question in answered)
        accepted = (
            await session.execute(select(ResearchSource).where(ResearchSource.research_id == research_id, ResearchSource.accepted.is_(True)))
        ).scalars().all()
        assert all(source.credibility_assessment["disclaimer"] for source in accepted)
        assert all(source.credibility_assessment["llm_screened"] is True for source in accepted)

    # --- Stage 5–6: approving findings finalizes review, but report generation stays explicit ---
    await graph.ainvoke(Command(resume={"approved": True}), config)
    graph_state = await graph.aget_state(config)
    assert graph_state.next == ()
    snap = await _snapshot(env, research_id)
    assert snap["status"] == "findings_approved"
    assert snap["findings_approved"] is True
    assert snap["report_count"] == 0
    assert "ReportDraft" not in env.llm.calls


async def test_graph_plan_rejection_ends_without_research(env) -> None:
    research_id = await _seed_research(env)
    graph = build_research_graph(env.app.state.workflow_deps, InMemorySaver())
    config = {"configurable": {"thread_id": research_id}}
    await graph.ainvoke({"research_id": research_id, "plan": None, "approved_plan": False}, config)
    await graph.ainvoke(Command(resume={"approved": False}), config)
    snap = await _snapshot(env, research_id)
    # Rejected plans do not start research; the API separately rejects this path with 400.
    assert snap["source_count"] == 0
    assert env.search.calls == 0
    state = await graph.aget_state(config)
    assert state.next == ()
