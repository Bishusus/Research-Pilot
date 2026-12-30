"""Evidence-strength and source-independence classification.

Strength is computed from the number of unique sources and unique publisher
domains, not from the number of evidence items. Several items from one
publication count as one source. A unique domain is a proxy for an independent
publisher; it is not proof of an independent study.
"""

from __future__ import annotations

from typing import Any

from app.schemas.evidence import EvidenceStrength

STRENGTH_LABELS: dict[str, str] = {
    "strong": "Strong: supported by three or more independent publishers.",
    "moderate": "Moderate: supported by two independent publishers.",
    "weak": "Weak: supported by one publisher or a single source.",
    "conflicting": "Conflicting: credible sources disagree on direction.",
    "insufficient": "Insufficient: available evidence cannot answer the question.",
}


def build_independence(
    evidence_items: list[dict[str, Any]],
    source_domains: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Count evidence items, unique sources and unique publisher domains."""
    domains = source_domains or {}
    source_ids = list(
        dict.fromkeys(str(item.get("source_id")) for item in evidence_items if item.get("source_id"))
    )
    unique_domains = sorted(
        {
            (domains.get(source_id) or source_id).lower()
            for source_id in source_ids
            if (domains.get(source_id) or source_id)
        }
    )
    return {
        "evidenceItems": len(evidence_items),
        "uniqueSources": len(source_ids),
        "uniqueDomains": len(unique_domains),
        "independentPublishers": len(unique_domains),
    }


def assess_strength(independence: dict[str, Any], coverage_status: str) -> EvidenceStrength:
    """Classify evidence strength without inflating repeated items from one source."""
    unique_sources = int(independence.get("uniqueSources") or 0)
    unique_domains = int(independence.get("uniqueDomains") or 0)
    if coverage_status == "insufficient_evidence" or not independence.get("evidenceItems"):
        return "insufficient"
    if coverage_status == "conflicting_evidence":
        return "conflicting"
    if unique_sources >= 3 and unique_domains >= 3:
        return "strong"
    if unique_sources >= 2 and unique_domains >= 2:
        return "moderate"
    return "weak"


__all__ = ["STRENGTH_LABELS", "assess_strength", "build_independence"]
