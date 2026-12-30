"""Pydantic validation and pure helper tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.planning import ApprovePlanRequest, ResearchRequest
from app.schemas.report import ReportDraft, SectionDraft, SectionUpdateRequest
from app.schemas.research import FollowUpRequest
from app.utils.text import canonicalize_url, estimate_hours_saved, title_from_topic
from tests.conftest import VALID_BRIEF


def test_valid_research_request_defaults_and_aliases() -> None:
    request = ResearchRequest.model_validate(VALID_BRIEF)
    assert request.report_type == "business"
    assert request.target_audience == "Engineering leadership"
    assert request.max_sources == 24
    assert request.model_dump(by_alias=True)["reportType"] == "business"


def test_research_request_trims_and_deduplicates() -> None:
    payload = {
        **VALID_BRIEF,
        "topic": "  A valid research topic with spaces  ",
        "sourceTypes": ["academic", "academic", "news"],
        "languages": ["English", " english ", "Nepali"],
    }
    request = ResearchRequest.model_validate(payload)
    assert request.topic == "A valid research topic with spaces"
    assert request.source_types == ["academic", "news"]
    assert request.languages == ["English", "Nepali"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("topic", "short"),
        ("objectives", "too short"),
        ("depth", "extreme"),
        ("reportType", "poem"),
        ("maxSources", 2),
        ("maxSources", 200),
        ("sourceTypes", []),
        ("languages", ["   "]),
        ("dateRange", "last_century"),
    ],
)
def test_research_request_rejects_invalid_values(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        ResearchRequest.model_validate({**VALID_BRIEF, field: value})


def test_approve_plan_questions_validation() -> None:
    body = ApprovePlanRequest.model_validate(
        {"questions": [{"id": "q_existing", "text": "  What drives adoption in teams?  ", "rationale": "  scope  "}]}
    )
    assert body.questions is not None
    assert body.questions[0].text == "What drives adoption in teams?"
    with pytest.raises(ValidationError):
        ApprovePlanRequest.model_validate({"questions": [{"text": "short"}]})
    with pytest.raises(ValidationError):
        ApprovePlanRequest.model_validate({"questions": []})


def test_follow_up_requires_meaningful_note() -> None:
    assert FollowUpRequest(note="  Compare small teams too.  ").note == "Compare small teams too."
    with pytest.raises(ValidationError):
        FollowUpRequest(note="hi")


def test_section_update_rejects_empty_content() -> None:
    with pytest.raises(ValidationError):
        SectionUpdateRequest(content=["   ", ""])
    update = SectionUpdateRequest(content=["  First   paragraph. "], bullets=["  A bullet. ", ""])
    assert update.content == ["First paragraph."]
    assert update.bullets == ["A bullet."]


def test_title_and_estimation_helpers() -> None:
    assert title_from_topic("the impact of agentic AI on software engineering teams") == "The Impact of Agentic AI on Software Engineering Teams"
    assert title_from_topic("AI in healthcare: a systematic review") == "AI in Healthcare: A Systematic Review"
    assert estimate_hours_saved(10) == 3.5
    assert estimate_hours_saved(0) == 0.0


def test_url_canonicalization_deduplicates_tracking_variants() -> None:
    a = canonicalize_url("https://Example.com/article/?utm_source=x&b=2#section")
    b = canonicalize_url("https://example.com/article?b=2")
    assert a == b
    assert canonicalize_url("javascript:alert(1)") == ""


def test_report_draft_requires_all_sections() -> None:
    section = SectionDraft(paragraphs=["Text with citation [[1]]."])
    with pytest.raises(ValidationError):
        ReportDraft(title="Title", subtitle="A sufficiently long subtitle")
