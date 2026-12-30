"""Conditional routing for the research workflow."""

from __future__ import annotations

from langgraph.graph import END

from app.graph.state import ResearchState


def route_after_plan(state: ResearchState) -> str:
    """Only approved plans continue to research execution."""
    return "execute_research" if state.get("approved_plan") else END


def route_after_findings(state: ResearchState) -> str:
    """Only approved findings are finalized for report generation."""
    return "finalize" if state.get("findings_approved") else END


def route_after_coverage(state: ResearchState) -> str:
    """Run bounded additional research only when a question lacks evidence."""
    return "additional_research" if state.get("needs_additional_research") else "synthesize"
