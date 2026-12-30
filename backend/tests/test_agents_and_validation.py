"""Citation handling, synthesis validation, screening and report validation tests."""

from __future__ import annotations

from datetime import datetime, timezone

from app.agents.evaluator import blend_evaluations, heuristic_evaluation
from app.agents.writer import clean_regenerated_section, validate_report_draft
from app.agents.synthesizer import sanitize_synthesis
from app.llm.prompts import planner_prompt
from app.schemas.planning import ResearchConfigSchema
from app.schemas.report import ReportDraft, SectionDraft
from app.schemas.source import (
    KeyDiscoverySchema,
    LLMSourceJudgement,
    QuestionFindingSchema,
    ResearchGapSchema,
    StatisticHighlightSchema,
    SynthesisDraft,
)
from app.schemas.planning import PlanDraft, QuestionDraft, ResearchAreaSchema
from app.core.errors import LLMError
from app.utils.text import numeric_tokens, sanitize_citations
from tests.conftest import VALID_BRIEF
import pytest


def _config() -> ResearchConfigSchema:
    return ResearchConfigSchema.model_validate(VALID_BRIEF)


def _source(source_id: str, text: str, **overrides) -> dict:
    return {
        "id": source_id,
        "title": "Field study of agentic AI teams",
        "url": f"https://www.nature.com/articles/{source_id}",
        "domain": "nature.com",
        "published_date": datetime(2025, 1, 10, tzinfo=timezone.utc),
        "snippet": "Snippet about agentic AI teams and productivity.",
        "extracted_content": text,
        "source_type": "academic",
        **overrides,
    }


def test_statistics_require_verbatim_numeric_token_in_cited_source() -> None:
    sources = [
        _source("src_a", "The trial reported a 42 percent improvement in release velocity across teams."),
        _source("src_b", "No numbers appear in this source."),
    ]
    draft = SynthesisDraft(
        executive_summary="A sufficiently long executive summary that summarizes the validated evidence base for readers.",
        question_findings=[
            QuestionFindingSchema(question_id="q1", findings="Supported finding text.", answered=True, supporting_source_ids=["src_a", "src_unknown"], confidence="high")
        ],
        key_discoveries=[
            KeyDiscoverySchema(title="Supported", description="A claim supported by src_a.", source_ids=["src_a"], confidence="high"),
            KeyDiscoverySchema(title="Unsupported", description="A claim with no valid source.", source_ids=["src_missing"], confidence="high"),
        ],
        statistics=[
            StatisticHighlightSchema(label="Valid stat", value="42 percent", description="Stated by source.", source_ids=["src_a"]),
            StatisticHighlightSchema(label="Wrong source", value="42 percent", description="Not stated by cited source.", source_ids=["src_b"]),
            StatisticHighlightSchema(label="Invented stat", value="87 percent", description="Nowhere in sources.", source_ids=["src_a"]),
            StatisticHighlightSchema(label="Unknown source", value="42 percent", description="Cited source does not exist.", source_ids=["src_unknown"]),
        ],
        contradictions=[],
        gaps=[ResearchGapSchema(title="Gap", description="Evidence gap description.", opportunity="Conduct more research.")],
    )
    result, validation = sanitize_synthesis(draft, [{"id": "q1", "text": "Question?"}], sources)
    assert [stat.label for stat in result.statistics] == ["Valid stat"]
    assert result.statistics[0].verified is True
    assert validation.dropped_statistics == 3
    # Unknown citation IDs removed; unsupported discovery marked low confidence.
    assert result.question_findings[0].supporting_source_ids == ["src_a"]
    assert validation.removed_citation_ids == 3  # includes the unknown statistic source
    unsupported = next(item for item in result.key_discoveries if item.title == "Unsupported")
    assert unsupported.source_ids == []
    assert unsupported.confidence == "low"
    assert "Low-confidence" in unsupported.description


def test_synthesis_drops_narrative_numbers_not_found_in_sources() -> None:
    sources = [_source("src_a", "Entry-level hiring fell by 22 percent in adopting firms.")]
    draft = SynthesisDraft(
        executive_summary="Generative AI affects entry-level roles. About 86 percent of executives plan cuts.",
        question_findings=[
            QuestionFindingSchema(
                question_id="q1",
                findings="Hiring fell by 22 percent. About 86 percent of executives plan cuts.",
                answered=True,
                supporting_source_ids=["src_a"],
                confidence="high",
            )
        ],
        key_discoveries=[
            KeyDiscoverySchema(title="Hiring decline", description="Hiring fell by 22 percent.", source_ids=["src_a"], confidence="high"),
            KeyDiscoverySchema(title="Firm response", description="Adopting firms changed junior roles.", source_ids=["src_a"], confidence="high"),
        ],
        statistics=[],
        contradictions=[],
        gaps=[ResearchGapSchema(title="Gap", description="Evidence gap description.", opportunity="Conduct more research.")],
    )
    result, validation = sanitize_synthesis(draft, [{"id": "q1", "text": "Question?"}], sources)
    assert validation.dropped_numeric_sentences >= 2
    assert "86" not in result.executive_summary
    assert "86" not in result.question_findings[0].findings
    assert "22 percent" in result.question_findings[0].findings
    assert "22 percent" in result.key_discoveries[0].description
    assert any("numbers not found in cited sources" in note for note in validation.notes)


def test_missing_question_answer_is_flagged_not_hidden() -> None:
    sources = [_source("src_a", "Evidence text with 42 percent improvement.")]
    draft = SynthesisDraft(
        executive_summary="A sufficiently long executive summary that summarizes the validated evidence base for readers.",
        question_findings=[
            QuestionFindingSchema(question_id="q1", findings="Supported answer for the first question.", answered=True, supporting_source_ids=["src_a"])
        ],
        key_discoveries=[
            KeyDiscoverySchema(title="One", description="Valid discovery.", source_ids=["src_a"]),
            KeyDiscoverySchema(title="Two", description="Second valid discovery.", source_ids=["src_a"]),
        ],
        statistics=[],
        contradictions=[],
        gaps=[ResearchGapSchema(title="Gap", description="Evidence gap description.", opportunity="Conduct more research.")],
    )
    result, validation = sanitize_synthesis(
        draft,
        [{"id": "q1", "text": "First?"}, {"id": "q2", "text": "Second?"}],
        sources,
    )
    assert validation.missing_question_answers == 1
    assert len(result.question_findings) == 2
    first, second = result.question_findings
    assert first.answered is True and first.supporting_source_ids == ["src_a"]
    assert second.answered is False and second.confidence == "low"
    assert "No sufficient evidence" in second.findings
    assert result.gaps


def test_claim_without_valid_source_marked_low_confidence() -> None:
    sources = [_source("src_a", "Evidence text.")]
    draft = SynthesisDraft(
        executive_summary="A sufficiently long executive summary that summarizes the validated evidence base for readers.",
        question_findings=[
            QuestionFindingSchema(question_id="q1", findings="Claim without source.", answered=True, supporting_source_ids=["src_nope"])
        ],
        key_discoveries=[
            KeyDiscoverySchema(title="One", description="No valid citation.", source_ids=[]),
            KeyDiscoverySchema(title="Two", description="Valid.", source_ids=["src_a"]),
        ],
        statistics=[],
        contradictions=[],
        gaps=[ResearchGapSchema(title="Gap", description="Evidence gap description.", opportunity="Conduct more research.")],
    )
    result, validation = sanitize_synthesis(draft, [{"id": "q1", "text": "Question?"}], sources)
    assert result.question_findings[0].answered is False
    assert result.question_findings[0].confidence == "low"
    assert "Low confidence" in result.question_findings[0].findings
    assert validation.low_confidence_claims >= 1


def test_sanitize_citations_keeps_only_in_range_numbers() -> None:
    cleaned = sanitize_citations("A claim [[1]][[3]] and bad [[0]][[7]] here.", 2)
    assert "[[1]]" in cleaned
    assert "[[3]]" not in cleaned
    assert "[[7]]" not in cleaned
    assert "[[0]]" not in cleaned
    assert numeric_tokens("42 percent") == ["42"]


def test_source_screening_is_explainable_and_marks_disclaimer() -> None:
    config = _config()
    good = _source(
        "src_good",
        "Agentic AI in software engineering teams improves productivity and code quality. " * 12,
        url="https://www.nature.com/articles/good",
    )
    weak = _source(
        "src_weak",
        "short",
        title="Unrelated note",
        url="https://www.reddit.com/r/test/comment",
        domain="reddit.com",
        extracted_content="short snippet",
    )
    baseline = {
        "src_good": heuristic_evaluation(good, config),
        "src_weak": heuristic_evaluation(weak, config),
    }
    judgements = [LLMSourceJudgement(source_id="src_good", relevance_score=92, credibility_level="high", credibility_notes="Strong evidence.")]
    evaluations = blend_evaluations([good, weak], judgements, baseline)
    good_eval, weak_eval = evaluations
    assert good_eval.accepted is True
    assert good_eval.relevance_score >= 45
    assert "not an independently verified credibility rating" in good_eval.disclaimer
    # Weak community source with little text is filtered out.
    assert weak_eval.accepted is False
    assert weak_eval.concerns


def _valid_report_draft() -> ReportDraft:
    paragraph = "A grounded paragraph with a citation [[1]]."
    section = SectionDraft(paragraphs=[paragraph])
    return ReportDraft(
        title="A Valid Report Title",
        subtitle="A sufficiently descriptive subtitle",
        executive_summary=section,
        introduction=section,
        research_objectives=section,
        methodology=section,
        findings=section,
        analysis=section,
        discussion=section,
        limitations=section,
        conclusion=section,
        recommendations=section,
        future_research=section,
    )


def test_report_validation_cleans_invalid_citations_and_keeps_required_structure() -> None:
    draft = _valid_report_draft()
    draft.findings = SectionDraft(paragraphs=["Invalid citation [[9]] is removed, valid [[1]] stays."])
    validation = validate_report_draft(draft, reference_count=2)
    keys = [section["section_key"] for section in validation.sections]
    assert keys == [
        "executive-summary",
        "introduction",
        "research-objectives",
        "methodology",
        "findings",
        "analysis",
        "discussion",
        "limitations",
        "conclusion",
        "recommendations",
        "future-research",
    ]
    findings = validation.sections[4]
    assert findings["heading"] == "Main Research Findings"
    assert validation.sections[5]["heading"] == "Detailed Analysis"
    assert "[[9]]" not in " ".join(findings["content"])
    assert "[[1]]" in " ".join(findings["content"])
    assert validation.invalid_citations_removed == 1


def test_report_validation_rejects_missing_section_or_citations() -> None:
    draft = _valid_report_draft()
    draft.limitations = SectionDraft(paragraphs=[])
    with pytest.raises(LLMError):
        validate_report_draft(draft, reference_count=2)

    no_citations = _valid_report_draft()
    empty_citation = SectionDraft(paragraphs=["A paragraph with no citation."])
    for attribute in ("executive_summary", "introduction", "research_objectives", "methodology", "findings", "analysis", "discussion", "limitations", "conclusion", "recommendations", "future_research"):
        setattr(no_citations, attribute, empty_citation)
    with pytest.raises(LLMError):
        validate_report_draft(no_citations, reference_count=2)


def test_regenerated_section_cleans_citations_and_rejects_empty() -> None:
    paragraphs, bullets = clean_regenerated_section(
        SectionDraft(paragraphs=["Rewritten claim [[1]] and invalid [[5]]."], bullets=["Point [[2]]."]),
        reference_count=2,
    )
    assert paragraphs == ["Rewritten claim [[1]] and invalid."]
    assert bullets == ["Point [[2]]."]
    with pytest.raises(LLMError):
        clean_regenerated_section(SectionDraft(paragraphs=["[[5]]"]), reference_count=2)


def test_planner_prompt_contains_brief_constraints() -> None:
    prompt = planner_prompt(_config(), 5)
    assert "The impact of agentic AI on software engineering teams" in prompt
    assert "exactly 5 research questions" in prompt
    assert "past_3_years" in prompt
    plan = PlanDraft(
        objective_summary="A sufficiently long objective summary for planning tests.",
        questions=[QuestionDraft(text="Question one text?"), QuestionDraft(text="Question two text?"), QuestionDraft(text="Question three text?")],
        methodology=["Step one", "Step two", "Step three"],
        research_areas=[ResearchAreaSchema(title="Area one", description="Description one"), ResearchAreaSchema(title="Area two", description="Description two")],
    )
    assert len(plan.questions) == 3
