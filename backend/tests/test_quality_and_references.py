"""Quality evaluation calibration and reference lifecycle tests."""

from __future__ import annotations

from app.agents.quality import combine_evaluation, deterministic_report_evaluation
from app.agents.references import (
    build_reference_summary,
    find_duplicate_sources,
    prune_unused_references,
)
from app.schemas.evidence import ReportEvaluationDraft
from app.schemas.planning import ResearchConfigSchema
from app.schemas.report import ReportDraft, SectionDraft
from tests.conftest import VALID_BRIEF


def _config() -> ResearchConfigSchema:
    return ResearchConfigSchema.model_validate(VALID_BRIEF)


def _evidence(**overrides):
    base = {
        "evidenceId": "ev1",
        "claim": "A reviewed field study reports a 42 percent improvement in release velocity.",
        "supporting_text": "A field study reports 42 percent improvement in release velocity across 12 teams.",
        "numerical_value": "42 percent",
        "unit": "percent",
        "population_or_sample": "12 software engineering teams",
        "sample_size": "12 teams",
        "methodology": "Field study across adopting teams",
        "limitations": "Short-term evidence base",
        "publication_date": "2025-02-01",
    }
    base.update(overrides)
    return base


def _ref(number: int = 1, source_id: str = "src_a", **overrides):
    base = {
        "number": number,
        "id": source_id,
        "title": "Agentic AI evidence report",
        "domain": "nature.com",
        "url": f"https://www.nature.com/articles/study-{source_id}",
        "author": "Test Author",
        "publishedAt": "2025-02-01T00:00:00Z",
        "retrievedAt": "2026-12-30T00:00:00Z",
        "publisher": "Test Publisher",
        "sourceType": "academic",
        "verificationStatus": "verified",
        "snippet": "A study reports 42 percent improvement in release velocity across 12 teams.",
        "extractedContent": "A study reports 42 percent improvement in release velocity across 12 teams.",
        "credibilityScore": 86.0,
        "evidence": [_evidence()],
    }
    base.update(overrides)
    return base


def _section(label: str, first: str, target_words: int = 115) -> SectionDraft:
    paragraphs = [first]
    index = 1
    while sum(len(item.split()) for item in paragraphs) < target_words:
        paragraphs.append(
            f"Additional {label} evidence point {index} links workflow adaptation and review discipline to reliable delivery outcomes [[1]]."
        )
        index += 1
    return SectionDraft(paragraphs=paragraphs)


def _draft(paragraph: str | None = None) -> ReportDraft:
    text = paragraph or (
        "Agentic AI in software engineering teams improves release velocity when teams pair adoption with code review [[1]]."
    )
    return ReportDraft(
        title="Agentic AI in Software Engineering Teams",
        subtitle="Evidence review of productivity, quality and adoption practices",
        executive_summary=_section("executive summary", text),
        introduction=_section("introduction", f"Software engineering teams face adoption choices. {text}"),
        research_objectives=_section(
            "research objectives",
            "This report addresses productivity, quality and adoption objectives for engineering leaders [[1]].",
        ),
        methodology=_section(
            "methodology",
            "Sources were searched, verified, screened, extracted and synthesized with citation checks [[1]].",
        ),
        findings=_section("findings", text),
        analysis=_section("analysis", "The evidence links productivity gains to workflow adaptation and review discipline [[1]]."),
        discussion=_section("discussion", "Leaders should measure quality and velocity together when adopting agentic tools [[1]]."),
        limitations=_section("limitations", "Long-term evidence across team sizes remains limited [[1]]."),
        conclusion=_section("conclusion", "Agentic AI can improve engineering throughput with clear guardrails [[1]]."),
        recommendations=_section("recommendations", "Teams should pair agentic tools with code review and measure quality alongside velocity [[1]]."),
        future_research=_section("future research", "Long-term studies across team sizes and regions are needed to confirm these findings [[1]]."),
    )


def _result(**overrides):
    base = {
        "questionFindings": [
            {"questionId": "q1", "answered": True, "supportingSourceIds": ["src_a"], "coverageStatus": "fully_supported"}
        ],
        "coverage": [{"questionId": "q1", "status": "fully_supported"}],
        "findings": [{"sourceIds": ["src_a"]}],
        "keyDiscoveries": [{"sourceIds": ["src_a"]}],
        "statistics": [{"sourceIds": ["src_a"]}],
        "contradictions": [],
    }
    base.update(overrides)
    return base


def _claims(source_ids=None):
    return [{"claimText": "Adoption improves release velocity.", "sourceIds": source_ids or ["src_a"], "evidenceIds": ["ev1"], "verificationStatus": "verified"}]


def _high_llm(**overrides) -> ReportEvaluationDraft:
    base = dict(
        relevance_score=92,
        coverage_score=90,
        evidence_score=88,
        citation_score=95,
        analytical_depth_score=86,
        consistency_score=90,
        writing_quality_score=88,
        statistical_reliability_score=92,
        completeness_score=94,
        source_quality_score=88,
        methodological_transparency_score=88,
        strengths=["Clear evidence synthesis."],
        improvement_suggestions=["Add more recent regional data if available."],
    )
    base.update(overrides)
    return ReportEvaluationDraft(**base)


# ----------------------------------------------------------------------
# Quality evaluation scenarios
# ----------------------------------------------------------------------
def test_valid_report_with_strong_evidence_scores_high_and_passes() -> None:
    deterministic = deterministic_report_evaluation(_draft(), [_ref()], _result(), _claims(), _config())
    assert deterministic["critical_failures"] == []
    assert deterministic["scores"]["citation_score"] == 100.0
    assert deterministic["scores"]["statistical_reliability_score"] == 100.0
    assert deterministic["scores"]["coverage_score"] == 100.0
    assert deterministic["scores"]["source_quality_score"] < 100.0 or deterministic["scores"]["source_quality_score"] == 86.0
    outcome = combine_evaluation(deterministic, _high_llm(), threshold=65.0, attempt=1)
    assert outcome.passed is True
    assert outcome.evaluation["dimension_details"]
    assert outcome.evaluation["strengths"]
    assert outcome.evaluation["revision_priority"] == []


def test_unsupported_factual_claim_is_flagged_critical() -> None:
    deterministic = deterministic_report_evaluation(
        _draft("A claim cites an unlinked source [[1]]."),
        [_ref()],
        _result(questionFindings=[{"questionId": "q1", "answered": True, "supportingSourceIds": ["src_other"], "coverageStatus": "fully_supported"}], findings=[], keyDiscoveries=[], statistics=[]),
        _claims(["src_other"]),
        _config(),
    )
    assert any("not mapped to a verified claim" in item for item in deterministic["critical_failures"])
    assert deterministic["scores"]["citation_score"] < 100.0
    outcome = combine_evaluation(deterministic, _high_llm(), threshold=65.0, attempt=1)
    assert outcome.passed is False


def test_numerical_claim_without_recorded_context_loses_statistical_reliability() -> None:
    thin_evidence = _evidence(
        population_or_sample=None,
        sample_size=None,
        methodology=None,
        limitations=None,
        publication_date=None,
    )
    deterministic = deterministic_report_evaluation(
        _draft("Release velocity rose by 42 percent across teams [[1]]."),
        [_ref(evidence=[thin_evidence])],
        _result(),
        _claims(),
        _config(),
    )
    assert deterministic["scores"]["statistical_reliability_score"] < 100.0
    assert any("lack recorded context" in item for item in deterministic["issues"])
    outcome = combine_evaluation(deterministic, _high_llm(statistical_reliability_score=98), threshold=65.0, attempt=1)
    # An LLM score cannot lift a capped deterministic dimension.
    assert outcome.evaluation["statistical_reliability_score"] < 100.0


def test_incomplete_research_question_coverage_cannot_score_100() -> None:
    result = {
        "questionFindings": [
            {"questionId": "q1", "answered": True, "supportingSourceIds": ["src_a"], "coverageStatus": "fully_supported"},
            {"questionId": "q2", "answered": True, "supportingSourceIds": ["src_a"], "coverageStatus": "partially_supported"},
        ],
        "coverage": [
            {"questionId": "q1", "status": "fully_supported"},
            {"questionId": "q2", "status": "partially_supported"},
        ],
        "findings": [{"sourceIds": ["src_a"]}],
        "keyDiscoveries": [{"sourceIds": ["src_a"]}],
        "statistics": [],
        "contradictions": [],
    }
    deterministic = deterministic_report_evaluation(_draft(), [_ref()], result, _claims(), _config())
    assert deterministic["scores"]["coverage_score"] < 100.0
    assert any("partially supported" in item for item in deterministic["issues"])
    outcome = combine_evaluation(deterministic, _high_llm(coverage_score=99), threshold=65.0, attempt=1)
    assert outcome.evaluation["coverage_score"] < 100.0


def test_contradictory_findings_not_reflected_reduce_consistency() -> None:
    result = _result(
        contradictions=[
            {"title": "Mixed effect", "description": "Sources disagree on direction.", "sourceIds": ["src_a"]}
        ]
    )
    deterministic = deterministic_report_evaluation(_draft(), [_ref()], result, _claims(), _config())
    assert deterministic["scores"]["consistency_score"] < 100.0
    assert any("contradiction" in item.lower() for item in deterministic["issues"])
    outcome = combine_evaluation(deterministic, _high_llm(consistency_score=99), threshold=65.0, attempt=1)
    assert outcome.evaluation["consistency_score"] < 100.0


def test_broken_citation_mapping_is_critical_and_caps_citation_accuracy() -> None:
    broken = _ref(id="", url="", title="Untitled source", domain="")
    deterministic = deterministic_report_evaluation(
        _draft("Claim with an unknown citation [[9]]."),
        [broken],
        _result(),
        _claims(),
        _config(),
    )
    assert deterministic["scores"]["citation_score"] < 100.0
    assert deterministic["critical_failures"]
    outcome = combine_evaluation(deterministic, _high_llm(citation_score=100), threshold=65.0, attempt=1)
    assert outcome.passed is False
    assert outcome.evaluation["citation_score"] < 100.0


def test_poor_analytical_depth_lowers_score_despite_good_writing() -> None:
    deterministic = deterministic_report_evaluation(_draft(), [_ref()], _result(), _claims(), _config())
    good_depth = combine_evaluation(deterministic, _high_llm(analytical_depth_score=90), threshold=65.0, attempt=1)
    poor_depth = combine_evaluation(
        deterministic,
        _high_llm(analytical_depth_score=20, writing_quality_score=95, identified_issues=["Mostly summarizes sources."]),
        threshold=65.0,
        attempt=1,
    )
    assert poor_depth.evaluation["analytical_depth_score"] == 20.0
    assert poor_depth.evaluation["overall_score"] < good_depth.evaluation["overall_score"]
    assert poor_depth.evaluation["findings"]["major"] or poor_depth.evaluation["findings"]["critical"]


def test_negated_unperformed_methods_are_not_flagged_as_fabricated() -> None:
    draft = _draft()
    draft.methodology = SectionDraft(
        paragraphs=[
            "No literature review, interviews, surveys or primary data collection was conducted. "
            "Sources were searched, verified, screened and evidence was extracted and synthesized with citation checks [[1]]."
        ]
    )
    deterministic = deterministic_report_evaluation(draft, [_ref()], _result(), _claims(), _config())
    assert not any("procedures that were not performed" in item for item in deterministic["critical_failures"])


def test_missing_methodology_details_reduce_transparency() -> None:
    draft = _draft()
    filler = "The document outlines a careful approach to the subject and considers relevant material from the reviewed documents [[1]]."
    paragraphs = [filler]
    while sum(len(item.split()) for item in paragraphs) < 115:
        paragraphs.append(" ".join(filler.split()[:-1]) + " [[1]].")
    draft.methodology = SectionDraft(paragraphs=paragraphs)
    deterministic = deterministic_report_evaluation(draft, [_ref()], _result(), _claims(), _config())
    assert deterministic["scores"]["methodological_transparency_score"] < 80.0
    assert any("limited detail" in item for item in deterministic["issues"])


# ----------------------------------------------------------------------
# Reference management scenarios
# ----------------------------------------------------------------------
def test_source_discovered_but_never_used_is_tracked_separately() -> None:
    summary = build_reference_summary(
        sources=[{"id": "src_a", "title": "A", "url": "https://nature.com/a", "accepted": False, "verificationStatus": "verified"}],
        evidence_source_ids=set(),
        finding_source_ids=set(),
        cited_source_ids=[],
    )
    assert summary["discovered"] == 1
    assert summary["accepted"] == 0
    assert summary["withEvidence"] == 0
    assert summary["usedInFindings"] == 0
    assert summary["citedInReport"] == 0
    assert summary["excluded"] == 1


def test_accepted_but_uncited_source_is_removed_and_renumbered() -> None:
    draft = _draft("A finding cites only the second source [[2]].")
    for attribute in (
        "executive_summary", "introduction", "research_objectives", "methodology", "findings",
        "analysis", "discussion", "limitations", "conclusion", "recommendations", "future_research",
    ):
        setattr(draft, attribute, SectionDraft(paragraphs=["A finding cites only the second source [[2]]."]))
    references = [_ref(1, "src_a"), _ref(2, "src_b")]
    updated, kept, unused, mapping = prune_unused_references(draft, references)
    assert [item["id"] for item in kept] == ["src_b"]
    assert [item["id"] for item in unused] == ["src_a"]
    assert mapping == {2: 1}
    assert "[[1]]" in " ".join(updated.findings.paragraphs)
    assert "[[2]]" not in " ".join(updated.findings.paragraphs)
    assert kept[0]["number"] == 1


def test_duplicate_source_with_different_urls_is_detected_but_similar_titles_are_not_merged() -> None:
    doi_duplicate = [
        {"id": "src_a", "title": "Agentic AI teams and release velocity", "url": "https://www.nature.com/articles/study-1"},
        {"id": "src_b", "title": "Agentic AI teams and release velocity", "url": "https://doi.org/10.1000/ABC123"},
        {"id": "src_c", "title": "Agentic AI teams and release velocity", "url": "https://publisher.example/article/123", "doi": "10.1000/abc123"},
    ]
    duplicates, groups = find_duplicate_sources(doi_duplicate)
    assert duplicates.get("src_b") == "src_a" or duplicates.get("src_c") == "src_a"
    assert groups and any(group["matchedBy"] == "title" for group in groups)

    doi_only = [
        {"id": "d1", "title": "Original title on publisher site", "url": "https://doi.org/10.5555/XYZ.42"},
        {"id": "d2", "title": "Different indexed title for the same record", "url": "https://repository.example/record?doi=10.5555/xyz.42"},
    ]
    duplicates_doi, groups_doi = find_duplicate_sources(doi_only)
    assert duplicates_doi == {"d2": "d1"}
    assert any(group["matchedBy"] == "doi" for group in groups_doi)

    similar_only = [
        {"id": "s1", "title": "Effects of social media on sleep quality among students", "url": "https://a.example/1"},
        {"id": "s2", "title": "Effects of social media on sleep quality among adolescents", "url": "https://b.example/2"},
    ]
    duplicates_similar, _groups = find_duplicate_sources(similar_only)
    assert duplicates_similar == {}


def test_citation_referencing_nonexistent_source_is_flagged() -> None:
    deterministic = deterministic_report_evaluation(
        _draft("A finding cites a missing source [[6]]."),
        [_ref(1, "src_a")],
        _result(),
        _claims(),
        _config(),
    )
    assert any("outside the reference list" in item for item in deterministic["critical_failures"])
    assert deterministic["scores"]["citation_score"] < 100.0


def test_reference_with_incomplete_metadata_is_flagged() -> None:
    incomplete = _ref(1, "src_a", title="Untitled source", domain="", url="not-a-url")
    deterministic = deterministic_report_evaluation(_draft(), [incomplete], _result(), _claims(), _config())
    assert deterministic["scores"]["citation_score"] < 100.0
    assert any("incomplete metadata" in item for item in deterministic["issues"])
    assert any("without a valid source URL" in item for item in deterministic["issues"])


def test_multiple_citations_to_same_source_are_allowed_and_counted_once() -> None:
    draft = _draft("First claim cites the source [[1]] and repeats it [[1]].")
    updated, kept, unused, mapping = prune_unused_references(draft, [_ref()])
    assert len(kept) == 1 and unused == [] and mapping == {1: 1}
    deterministic = deterministic_report_evaluation(updated, kept, _result(), _claims(), _config())
    assert deterministic["scores"]["citation_score"] == 100.0
    assert deterministic["checks"]["citation_count"] >= 2


def test_multiple_sources_can_support_one_claim() -> None:
    draft = _draft("Release velocity rose by 42 percent across teams [[1]][[2]].")
    references = [
        _ref(1, "src_a"),
        _ref(2, "src_b", title="Independent replication of agentic AI team outcomes", url="https://www.science.org/article/study-src_b"),
    ]
    updated, kept, unused, mapping = prune_unused_references(draft, references)
    assert [item["id"] for item in kept] == ["src_a", "src_b"]
    assert unused == [] and mapping == {1: 1, 2: 2}
    claims = _claims(["src_a", "src_b"])
    deterministic = deterministic_report_evaluation(updated, kept, _result(), claims, _config())
    assert deterministic["scores"]["citation_score"] == 100.0
    assert deterministic["scores"]["statistical_reliability_score"] == 100.0


def test_inaccessible_or_unverified_source_caps_source_quality() -> None:
    deterministic = deterministic_report_evaluation(
        _draft(),
        [_ref(verificationStatus="unverified", credibilityScore=95.0)],
        _result(),
        _claims(),
        _config(),
    )
    assert deterministic["scores"]["source_quality_score"] < 100.0
    assert any("not fully verified" in item for item in deterministic["issues"])
    outcome = combine_evaluation(deterministic, _high_llm(source_quality_score=100), threshold=65.0, attempt=1)
    assert outcome.evaluation["source_quality_score"] < 100.0


def test_conflicting_evidence_is_preserved_and_lowers_coverage_score() -> None:
    result = {
        "questionFindings": [
            {"questionId": "q1", "answered": True, "supportingSourceIds": ["src_a", "src_b"], "coverageStatus": "conflicting_evidence"}
        ],
        "coverage": [
            {
                "questionId": "q1",
                "status": "conflicting_evidence",
                "supportingEvidenceIds": ["ev1", "ev2"],
                "contradictoryEvidenceIds": ["ev1", "ev2"],
                "sourceIds": ["src_a", "src_b"],
            }
        ],
        "findings": [{"sourceIds": ["src_a", "src_b"]}],
        "keyDiscoveries": [{"sourceIds": ["src_a", "src_b"]}],
        "statistics": [],
        "contradictions": [{"title": "Opposing effects", "description": "Sources disagree.", "sourceIds": ["src_a", "src_b"]}],
    }
    references = [
        _ref(1, "src_a"),
        _ref(2, "src_b", title="Independent replication of agentic AI team outcomes", url="https://www.science.org/article/study-src_b"),
    ]
    deterministic = deterministic_report_evaluation(_draft(), references, result, _claims(["src_a", "src_b"]), _config())
    assert deterministic["scores"]["coverage_score"] == 85.0
    assert deterministic["checks"]["conflicting_evidence_questions"] == ["q1"]
    assert any("conflicting evidence" in item for item in deterministic["issues"])
