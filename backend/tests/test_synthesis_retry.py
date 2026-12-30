"""Synthesis retries once with a compact prompt when the model output is cut off."""

from __future__ import annotations

import pytest

from app.agents.synthesizer import SynthesizerAgent
from app.core.errors import LLMError, LLMOutputTruncatedError
from app.schemas.planning import ResearchConfigSchema
from app.schemas.source import (
    KeyDiscoverySchema,
    QuestionFindingSchema,
    ResearchGapSchema,
    SynthesisDraft,
)
from tests.conftest import VALID_BRIEF


def _draft() -> SynthesisDraft:
    return SynthesisDraft(
        executive_summary=(
            "The reviewed evidence indicates that team practices shape delivery outcomes across the "
            "studied organizations."
        ),
        question_findings=[
            QuestionFindingSchema(
                question_id="q1",
                findings="The reviewed source links workflow adaptation with better delivery outcomes.",
                answered=True,
                supporting_source_ids=["src_a"],
                confidence="medium",
            )
        ],
        key_discoveries=[
            KeyDiscoverySchema(
                title="Workflow adaptation matters",
                description="The reviewed source connects workflow adaptation with delivery outcomes.",
                source_ids=["src_a"],
                confidence="medium",
            ),
            KeyDiscoverySchema(
                title="Evidence base is narrow",
                description="Only one reviewed source addresses the question directly.",
                source_ids=["src_a"],
                confidence="low",
            ),
        ],
        gaps=[
            ResearchGapSchema(
                title="Narrow evidence base",
                description="Few reviewed sources address the question directly.",
                opportunity="Run a follow-up review with more sources.",
            )
        ],
    )


class _FakeLLM:
    def __init__(self, error: Exception | None, fail_times: int = 0) -> None:
        self.error = error
        self.fail_times = fail_times
        self.prompts: list[str] = []

    async def structured(self, schema, *, system: str, user: str):  # noqa: ANN001, ANN201
        self.prompts.append(user)
        if self.error is not None and len(self.prompts) <= self.fail_times:
            raise self.error
        return _draft()


async def _run(llm: _FakeLLM):
    agent = SynthesizerAgent(llm)
    return await agent.synthesize(
        ResearchConfigSchema.model_validate(VALID_BRIEF),
        [{"id": "q1", "text": "How do team practices affect delivery outcomes?"}],
        [
            {
                "id": "src_a",
                "title": "Field review of team practices",
                "url": "https://example.org/review",
                "domain": "example.org",
                "snippet": "A review of team practices and delivery outcomes.",
                "extracted_content": "The review links workflow adaptation with delivery outcomes across teams.",
                "source_type": "academic",
            }
        ],
        None,
        None,
    )


def test_synthesis_retries_once_with_compact_prompt_after_truncation() -> None:
    import asyncio

    llm = _FakeLLM(
        LLMOutputTruncatedError("The AI model reached its output limit before it finished the response."),
        fail_times=1,
    )
    result, _validation = asyncio.run(_run(llm))

    assert len(llm.prompts) == 2
    assert "COMPACT MODE" not in llm.prompts[0]
    assert "COMPACT MODE" in llm.prompts[1]
    assert result.question_findings[0].answered is True


def test_synthesis_fails_honestly_when_compact_retry_is_also_truncated() -> None:
    import asyncio

    llm = _FakeLLM(
        LLMOutputTruncatedError("The AI model reached its output limit before it finished the response."),
        fail_times=2,
    )
    with pytest.raises(LLMOutputTruncatedError):
        asyncio.run(_run(llm))
    assert len(llm.prompts) == 2


def test_synthesis_does_not_retry_other_llm_errors() -> None:
    import asyncio

    llm = _FakeLLM(LLMError("The AI model request failed: invalid request."), fail_times=1)
    with pytest.raises(LLMError):
        asyncio.run(_run(llm))
    assert len(llm.prompts) == 1
