"""Tests for evidence strength, source independence and source classification."""

from app.agents.evaluator import classify_source_class
from app.agents.evidence_strength import assess_strength, build_independence


def _items(*source_ids: str) -> list[dict]:
    return [{"evidence_id": f"ev{i}", "source_id": source_id} for i, source_id in enumerate(source_ids)]


def test_repeated_items_from_one_source_are_not_independent_corroboration() -> None:
    independence = build_independence(_items("s1", "s1", "s1", "s1"), {"s1": "example.org"})
    assert independence["evidenceItems"] == 4
    assert independence["uniqueSources"] == 1
    assert independence["uniqueDomains"] == 1
    assert assess_strength(independence, "partially_supported") == "weak"


def test_strength_uses_unique_sources_and_domains() -> None:
    two = build_independence(_items("s1", "s2"), {"s1": "nature.com", "s2": "science.org"})
    assert assess_strength(two, "fully_supported") == "moderate"
    three = build_independence(_items("s1", "s2", "s3"), {"s1": "nature.com", "s2": "science.org", "s3": "who.int"})
    assert assess_strength(three, "fully_supported") == "strong"
    same_domain = build_independence(_items("s1", "s2"), {"s1": "nature.com", "s2": "nature.com"})
    assert assess_strength(same_domain, "fully_supported") == "weak"
    assert assess_strength(three, "conflicting_evidence") == "conflicting"
    assert assess_strength(build_independence([], {}), "insufficient_evidence") == "insufficient"


def test_source_classification_distinguishes_quality_tiers() -> None:
    assert classify_source_class("nature.com") == "academic_research"
    assert classify_source_class("who.int") == "institutional_publication"
    assert classify_source_class("mckinsey.com") == "industry_report"
    assert classify_source_class("reuters.com") == "news_article"
    assert classify_source_class("linkedin.com") == "opinion_piece"
    assert classify_source_class("example.xyz") == "other"
