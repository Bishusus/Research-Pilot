"""Research planner agent: brief -> structured ResearchPlan."""

from __future__ import annotations

from app.llm.model import StructuredLLM
from app.llm.prompts import PLANNER_SYSTEM, planner_prompt
from app.schemas.planning import (
    DEPTH_ESTIMATED_DURATION,
    DEPTH_TARGET_QUESTIONS,
    DEPTH_TARGET_SOURCES,
    PlanDraft,
    ResearchConfigSchema,
)


class PlannerAgent:
    def __init__(self, llm: StructuredLLM) -> None:
        self.llm = llm

    async def create_plan(self, config: ResearchConfigSchema) -> PlanDraft:
        target = DEPTH_TARGET_QUESTIONS[config.depth]
        draft = await self.llm.structured(
            PlanDraft,
            system=PLANNER_SYSTEM,
            user=planner_prompt(config, target),
        )
        # Enforce the requested depth even if the model returns extra questions.
        questions = list(draft.questions[:target])
        cleaned_questions = [
            question.model_copy(update={"text": " ".join(question.text.split())})
            for question in questions
            if len(question.text.strip()) >= 8
        ]
        if len(cleaned_questions) < 3:
            cleaned_questions = list(draft.questions)
        if len(cleaned_questions) < 3:
            raise ValueError("The planner returned fewer than three valid research questions.")
        return draft.model_copy(update={"questions": cleaned_questions[:max(3, target)]})


def estimated_sources_for(config: ResearchConfigSchema) -> int:
    return max(1, min(config.max_sources, DEPTH_TARGET_SOURCES[config.depth]))


def estimated_duration_for(config: ResearchConfigSchema) -> str:
    return DEPTH_ESTIMATED_DURATION[config.depth]
