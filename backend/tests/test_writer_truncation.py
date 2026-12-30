"""Writer truncation handling: one compact retry, then an honest failure."""

from __future__ import annotations

import pytest

from app.agents.writer import WriterAgent
from app.core.errors import LLMOutputTruncatedError
from app.schemas.planning import ResearchConfigSchema
from tests.conftest import VALID_BRIEF, FakeLLM


class TruncatingThenGoodLLM:
    def __init__(self, fail_times: int) -> None:
        self.fail_times = fail_times
        self.calls = 0
        self.users: list[str] = []

    async def structured(self, schema, *, system: str, user: str):
        self.calls += 1
        self.users.append(user)
        if self.calls <= self.fail_times:
            raise LLMOutputTruncatedError("Completion token limit reached.")
        return await FakeLLM().structured(schema, system=system, user=user)


def _args():
    config = ResearchConfigSchema.model_validate(VALID_BRIEF)
    plan = {"questions": [{"id": "q1", "text": "Question?"}], "methodology": []}
    result = {
        "executiveSummary": "Summary",
        "questionFindings": [{"questionId": "q1", "findings": "Finding.", "answered": True, "supportingSourceIds": ["src_a"]}],
        "keyDiscoveries": [{"title": "T", "description": "D", "sourceIds": ["src_a"]}],
        "findings": [],
        "statistics": [],
        "contradictions": [],
        "gaps": [],
        "coverage": [{"questionId": "q1", "status": "fully_supported"}],
    }
    references = [
        {
            "number": 1,
            "id": "src_a",
            "title": "Agentic AI evidence report",
            "domain": "nature.com",
            "url": "https://www.nature.com/articles/study-1",
            "publishedAt": "2025-02-01",
            "snippet": "A study reports 42 percent improvement in release velocity across 12 teams.",
            "extractedContent": "A study reports 42 percent improvement in release velocity across 12 teams.",
        }
    ]
    claims = [{"claimText": "Adoption improves release velocity.", "sourceIds": ["src_a"], "evidenceIds": ["ev1"], "verificationStatus": "verified"}]
    return config, plan, result, references, claims


@pytest.mark.asyncio
async def test_writer_retries_once_in_compact_mode_after_truncation() -> None:
    llm = TruncatingThenGoodLLM(fail_times=1)
    config, plan, result, references, claims = _args()
    draft, _validation = await WriterAgent(llm).generate_report(config, plan, result, references, claims)
    assert draft.title
    assert llm.calls == 2
    assert "COMPACT MODE" not in llm.users[0]
    assert "COMPACT MODE" in llm.users[1]


@pytest.mark.asyncio
async def test_writer_does_not_retry_compact_more_than_once() -> None:
    llm = TruncatingThenGoodLLM(fail_times=5)
    config, plan, result, references, claims = _args()
    with pytest.raises(LLMOutputTruncatedError):
        await WriterAgent(llm).generate_report(config, plan, result, references, claims)
    assert llm.calls == 2
