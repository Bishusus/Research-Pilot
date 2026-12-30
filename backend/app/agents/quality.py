"""Report quality evaluation: deterministic checks plus an LLM review.

Programmatic checks decide citation validity, citation range, number
traceability, completeness and repetition. LLM scores are advisory judgements
and are never treated as proof of factual correctness.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.llm.model import StructuredLLM
from app.llm.prompts import REPORT_EVALUATOR_SYSTEM, report_evaluation_prompt
from app.schemas.evidence import ReportEvaluationDraft
from app.schemas.planning import ResearchConfigSchema
from app.schemas.report import ReportDraft
from app.utils.text import CITATION_PATTERN, normalize_whitespace, numeric_tokens

logger = logging.getLogger(__name__)

SECTION_FIELDS: list[tuple[str, str]] = [
    ("executive-summary", "executive_summary"),
    ("introduction", "introduction"),
    ("research-objectives", "research_objectives"),
    ("methodology", "methodology"),
    ("findings", "findings"),
    ("analysis", "analysis"),
    ("discussion", "discussion"),
    ("limitations", "limitations"),
    ("conclusion", "conclusion"),
    ("recommendations", "recommendations"),
    ("future-research", "future_research"),
]

DEPTH_MIN_WORDS = {"quick": 550, "standard": 900, "comprehensive": 1700}
UNPERFORMED_METHOD_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bliterature review\b", re.I), "literature review"),
    (re.compile(r"\bsystematic review\b", re.I), "systematic review"),
    (re.compile(r"\bmeta[- ]analysis\b", re.I), "meta-analysis"),
    (
        re.compile(
            r"\b(?:conducted|performed|ran|carried out)\b[^.]{0,50}\b(?:survey|interviews?|experiment|focus groups?|questionnaires?|regression|statistical analysis)\b",
            re.I,
        ),
        "primary data collection or statistical analysis",
    ),
    (
        re.compile(r"\b(?:interviews?|focus groups?|questionnaires?)\s+(?:were|was)\s+(?:conducted|performed|used|collected)\b", re.I),
        "interviews or surveys",
    ),
    (re.compile(r"\bprimary data\b", re.I), "primary data collection"),
    (re.compile(r"\brandomi[sz]ed controlled\b", re.I), "experiment"),
]

QUANTITATIVE_PATTERN = re.compile(
    r"(?:[€$£]\s?\d[\d,.]*\s?(?:million|billion|thousand)?|\d[\d,.]*\s?(?:%|percent(?:age)?(?:\s+points?)?|million|billion|trillion|thousand|times|x\b|USD|EUR|GBP|dollars?|euros?|pounds?|people|users|customers|employees|workers|companies|firms|organizations?|respondents|participants))",
    re.I,
)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "about", "what", "which", "how", "are",
    "was", "were", "will", "can", "could", "should", "would", "their", "there", "have", "has", "been",
    "being", "between", "among", "than", "then", "also", "more", "most", "less", "over", "under", "does",
    "not", "but", "its", "our", "your", "you", "they", "them", "these", "those", "may", "might", "must",
    "when", "where", "why", "who", "a", "an", "of", "to", "in", "on", "by", "or", "as", "at", "is", "be",
    "it", "if", "we", "us", "i", "research", "report", "study",
}


def _terms(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z][a-z0-9\-]{2,}", (text or "").lower()) if token not in STOPWORDS}


def _reference_text(reference: dict[str, Any]) -> str:
    return " ".join(
        str(reference.get(key) or "")
        for key in ("title", "snippet", "extractedContent", "extracted_content", "content")
    ).replace(",", "").lower()


def _quantitative_tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for match in QUANTITATIVE_PATTERN.finditer(text or ""):
        for token in numeric_tokens(match.group(0)):
            if token not in tokens:
                tokens.append(token)
    return tokens


def repetition_metrics(draft: ReportDraft) -> dict[str, Any]:
    """Measure repeated long sentences and paragraphs repeated across sections."""
    sentences: list[str] = []
    paragraph_locations: dict[str, set[str]] = {}
    for key, attribute in SECTION_FIELDS:
        section = getattr(draft, attribute)
        for paragraph in list(section.paragraphs) + list(section.bullets):
            normalized = normalize_whitespace(paragraph).lower()
            if not normalized:
                continue
            paragraph_locations.setdefault(normalized, set()).add(key)
            for sentence in SENTENCE_SPLIT.split(normalized):
                cleaned = sentence.strip()
                if len(cleaned.split()) >= 8:
                    sentences.append(cleaned)
    duplicate_sentences = len(sentences) - len(set(sentences))
    repeated_across_sections = [text for text, keys in paragraph_locations.items() if len(keys) > 1]
    total_units = max(1, len(sentences) + len(repeated_across_sections))
    penalty_units = duplicate_sentences + len(repeated_across_sections) * 2
    ratio = min(1.0, penalty_units / total_units)
    return {
        "sentence_count": len(sentences),
        "duplicate_sentence_count": duplicate_sentences,
        "repeated_paragraphs_across_sections": len(repeated_across_sections),
        "repetition_ratio": round(ratio, 3),
    }


def _methodology_failures(draft: ReportDraft, config: ResearchConfigSchema) -> list[str]:
    """Detect methodology statements that contradict the recorded workflow or search scope."""
    text = " ".join(
        normalize_whitespace(item)
        for item in list(draft.methodology.paragraphs) + list(draft.methodology.bullets)
        if normalize_whitespace(item)
    )
    failures: list[str] = []
    found = [label for pattern, label in UNPERFORMED_METHOD_PATTERNS if pattern.search(text)]
    if found:
        failures.append(
            "Methodology describes procedures that were not performed: " + ", ".join(dict.fromkeys(found)) + "."
        )
    if config.date_range != "any":
        span = {"past_year": 1, "past_3_years": 3, "past_5_years": 5}.get(config.date_range, 5)
        current_year = datetime.now(timezone.utc).year
        start_year = current_year - span
        config_years = {
            int(year)
            for year in re.findall(r"\b(?:19|20)\d{2}\b", f"{config.topic} {config.objectives} {config.additional_instructions}")
        }
        mentioned_years = {int(year) for year in re.findall(r"\b(?:19|20)\d{2}\b", text)}
        bad_years = sorted(
            year for year in mentioned_years if (year < start_year or year > current_year + 1) and year not in config_years
        )
        if bad_years:
            failures.append(
                f"Methodology cites publication years outside the configured date range ({config.date_range}): {bad_years}."
            )
    return failures


def deterministic_report_evaluation(
    draft: ReportDraft,
    references: list[dict[str, Any]],
    result: dict[str, Any],
    claims: list[dict[str, Any]],
    config: ResearchConfigSchema,
) -> dict[str, Any]:
    """Programmatic validation of structure, citations, numbers, coverage and repetition."""
    issues: list[str] = []
    critical: list[str] = []
    reference_by_number: dict[int, dict[str, Any]] = {}
    for index, reference in enumerate(references, start=1):
        number = int(reference.get("number") or index)
        reference_by_number[number] = reference

    verified_source_ids: set[str] = set()
    for claim in claims or []:
        verified_source_ids.update(str(item) for item in (claim.get("sourceIds") or claim.get("source_ids") or []))
    for finding in result.get("findings") or []:
        verified_source_ids.update(str(item) for item in finding.get("sourceIds") or finding.get("source_ids") or [])
    for discovery in result.get("keyDiscoveries") or []:
        verified_source_ids.update(str(item) for item in discovery.get("sourceIds") or [])
    for statistic in result.get("statistics") or []:
        verified_source_ids.update(str(item) for item in statistic.get("sourceIds") or [])
    for contradiction in result.get("contradictions") or []:
        verified_source_ids.update(str(item) for item in contradiction.get("sourceIds") or [])
    for question_finding in result.get("questionFindings") or []:
        verified_source_ids.update(str(item) for item in question_finding.get("supportingSourceIds") or [])

    text_parts: list[str] = [draft.title, draft.subtitle]
    citation_numbers: list[int] = []
    paragraph_units: list[tuple[str, str]] = []
    for key, attribute in SECTION_FIELDS:
        section = getattr(draft, attribute)
        paragraphs = [normalize_whitespace(item) for item in section.paragraphs if normalize_whitespace(item)]
        bullets = [normalize_whitespace(item) for item in section.bullets if normalize_whitespace(item)]
        if not paragraphs:
            critical.append(f"Missing or empty required section: {key}.")
        for item in paragraphs + bullets:
            text_parts.append(item)
            paragraph_units.append((key, item))
            citation_numbers.extend(int(match.group(1)) for match in CITATION_PATTERN.finditer(item))

    methodology_failures = _methodology_failures(draft, config)
    if methodology_failures:
        issues.extend(methodology_failures)
        critical.extend(methodology_failures)
    word_count = sum(len(unit.split()) for _key, unit in paragraph_units)
    min_words = DEPTH_MIN_WORDS.get(config.depth, 900)
    if word_count < min_words and not any("too short" in item for item in critical):
        short_message = f"Report is too short for {config.depth} depth: {word_count} words (minimum {min_words})."
        issues.append(short_message)
        critical.append(short_message)

    if not references:
        critical.append("Report has no references.")
    if not citation_numbers:
        critical.append("Report contains no inline citations.")

    invalid_numbers = sorted({number for number in citation_numbers if number not in reference_by_number})
    unknown_reference_ids = [
        number
        for number, reference in reference_by_number.items()
        if not str(reference.get("id") or "").strip()
    ]
    if invalid_numbers:
        critical.append(f"Citation numbers outside the reference list: {invalid_numbers}.")
    if unknown_reference_ids:
        critical.append("Some references have no stored source record.")

    # Duplicate references and references without a URL are integrity issues.
    seen_reference_keys: dict[str, list[int]] = {}
    for number, reference in reference_by_number.items():
        for key in (str(reference.get("id") or "").strip().lower(), str(reference.get("url") or "").strip().lower().rstrip("/")):
            if key:
                seen_reference_keys.setdefault(key, []).append(number)
    duplicate_reference_numbers = sorted(
        {number for numbers in seen_reference_keys.values() if len(numbers) > 1 for number in numbers}
    )
    if duplicate_reference_numbers:
        issues.append(f"Duplicate references detected at number(s): {duplicate_reference_numbers}.")
    references_missing_url = [
        number for number, reference in reference_by_number.items() if not str(reference.get("url") or "").strip().startswith(("http://", "https://"))
    ]
    if references_missing_url:
        issues.append(f"Reference(s) without a valid source URL: {references_missing_url}.")

    unlinked_citations = sorted(
        {
            number
            for number in citation_numbers
            if number in reference_by_number
            and str(reference_by_number[number].get("id") or "") not in verified_source_ids
        }
    )
    if unlinked_citations:
        unlinked_message = (
            f"Cited reference number(s) not mapped to a verified claim in stored evidence: {unlinked_citations}."
        )
        issues.append(unlinked_message)
        critical.append(unlinked_message)

    used_numbers = set(citation_numbers)
    uncited_references = [number for number in reference_by_number if number not in used_numbers]
    if uncited_references:
        issues.append(f"{len(uncited_references)} reference(s) are listed but never cited in the report text.")

    # Numerical claims: every quantitative sentence with a citation must be traceable to a cited source.
    unsupported_numeric: list[str] = []
    uncited_numeric: list[str] = []
    checked_numeric = 0
    for _section_key, unit in paragraph_units:
        for sentence in SENTENCE_SPLIT.split(unit) or [unit]:
            tokens = _quantitative_tokens(sentence)
            if not tokens:
                continue
            checked_numeric += 1
            cited = [int(match.group(1)) for match in CITATION_PATTERN.finditer(sentence)]
            valid_cited = [number for number in cited if number in reference_by_number]
            if not valid_cited:
                uncited_numeric.append(sentence[:160])
                continue
            cited_text = " ".join(_reference_text(reference_by_number[number]) for number in valid_cited)
            missing_tokens = [token for token in tokens if token not in cited_text]
            if missing_tokens:
                unsupported_numeric.append(sentence[:160])
    if uncited_numeric:
        samples = " | ".join(f"\"{item}\"" for item in uncited_numeric[:5])
        uncited_message = f"{len(uncited_numeric)} numerical claim(s) have no inline citation: {samples}"
        issues.append(uncited_message)
        critical.append(uncited_message)
    if unsupported_numeric:
        samples = " | ".join(f"\"{item}\"" for item in unsupported_numeric[:5])
        msg = f"{len(unsupported_numeric)} numerical claim(s) are not found in the cited source text: {samples}"
        issues.append(msg)
        critical.append(msg)
    statistical_score = max(0.0, 100.0 - 40.0 * len(unsupported_numeric) - 15.0 * len(uncited_numeric))

    # Topic relevance from real word overlap with topic + objectives.
    report_text = " ".join(text_parts)
    topic_terms = _terms(f"{config.topic} {config.objectives}")
    report_terms = _terms(report_text)
    topic_overlap = len(topic_terms & report_terms) / max(1, len(topic_terms)) if topic_terms else 0.0
    relevance_score = min(100.0, round(30.0 + topic_overlap * 90.0))
    if topic_overlap == 0.0:
        critical.append("Report text does not address the original research topic.")

    # Coverage: every question should be supported or explicitly limited.
    coverage_rows = result.get("coverage") or []
    coverage_scores: list[float] = []
    coverage_by_question = {str(item.get("questionId") or item.get("question_id")): item for item in coverage_rows}
    question_findings = result.get("questionFindings") or []
    insufficient_questions: list[str] = []
    for item in question_findings:
        question_id = str(item.get("questionId") or "")
        coverage = coverage_by_question.get(question_id)
        status = str((coverage or {}).get("status") or item.get("coverageStatus") or "")
        if status == "fully_supported":
            coverage_scores.append(100.0)
        elif status == "conflicting_evidence":
            coverage_scores.append(85.0)
        elif status == "partially_supported":
            coverage_scores.append(60.0)
        elif status == "insufficient_evidence":
            coverage_scores.append(25.0)
            insufficient_questions.append(question_id)
        else:
            coverage_scores.append(90.0 if item.get("answered") else 35.0)
            if not item.get("answered"):
                insufficient_questions.append(question_id)
    if not coverage_scores and coverage_rows:
        mapping = {"fully_supported": 100.0, "conflicting_evidence": 85.0, "partially_supported": 60.0, "insufficient_evidence": 25.0}
        for row in coverage_rows:
            status = str(row.get("status") or "")
            coverage_scores.append(mapping.get(status, 50.0))
            if status == "insufficient_evidence":
                insufficient_questions.append(str(row.get("questionId") or ""))
    coverage_score = round(sum(coverage_scores) / len(coverage_scores), 1) if coverage_scores else 60.0
    limitations_text = " ".join(
        normalize_whitespace(item) for item in getattr(draft, "limitations").paragraphs + getattr(draft, "limitations").bullets
    ).lower()
    acknowledges_gaps = any(
        marker in limitations_text
        for marker in ("insufficient", "no sufficient", "not enough", "limited evidence", "could not be answered", "lack of evidence", "conflicting")
    )
    if insufficient_questions and not acknowledges_gaps:
        issues.append("Limitations do not acknowledge research questions with insufficient evidence.")
        coverage_score = max(0.0, coverage_score - 20.0)

    # Repetition / writing quality.
    repeat = repetition_metrics(draft)
    writing_score = max(15.0, round(100.0 - repeat["repetition_ratio"] * 100.0))
    if repeat["repetition_ratio"] >= 0.35:
        issues.append("Report has repeated sentences or paragraphs across sections.")

    # Evidence base checks.
    linked_refs = sum(
        1
        for reference in reference_by_number.values()
        if str(reference.get("id") or "") in verified_source_ids
    )
    linked_ratio = linked_refs / max(1, len(reference_by_number))
    evidence_score = round(30.0 + linked_ratio * 50.0 + min(20.0, len(reference_by_number) * 3.0), 1)
    if not references:
        evidence_score = 0.0

    # Source quality: mean screening credibility of the cited sources when recorded.
    credibility_values = [
        float(reference["credibilityScore"])
        for reference in reference_by_number.values()
        if isinstance(reference.get("credibilityScore"), (int, float))
    ]
    if credibility_values:
        source_quality_score = round(sum(credibility_values) / len(credibility_values), 1)
        source_quality_basis = f"Mean screening credibility of {len(credibility_values)} cited source(s); automated screening, not verified ratings."
    else:
        source_quality_score = 60.0
        source_quality_basis = "Source credibility scores were not recorded for these references; neutral fallback used."

    # Methodological transparency: methodology section names the recorded process steps.
    methodology_text = " ".join(
        normalize_whitespace(item)
        for item in list(draft.methodology.paragraphs) + list(draft.methodology.bullets)
    ).lower()
    process_markers = ("search", "verif", "screen", "evidence", "citation", "workflow", "question", "synthes")
    marker_hits = sum(1 for marker in process_markers if marker in methodology_text)
    methodological_transparency_score = round(min(95.0, 40.0 + marker_hits * 8.0), 1) if methodology_text else 0.0
    if marker_hits < 3:
        issues.append("Methodology section gives limited detail about the recorded research process.")

    if not critical and word_count >= min_words:
        completeness_score = 100.0
    elif word_count < min_words:
        completeness_score = round(min(85.0, max(30.0, 100.0 * word_count / max(1, min_words))), 1)
    else:
        completeness_score = 55.0
    if word_count < 150:
        issues.append("Report is very short relative to a complete research report.")

    citation_score = 100.0
    citation_score -= 45.0 * len(invalid_numbers) + 45.0 * bool(unknown_reference_ids)
    citation_score -= min(30.0, 10.0 * len(unlinked_citations))
    if not citation_numbers or not references:
        citation_score = 0.0
    citation_score = max(0.0, round(citation_score, 1))

    scores = {
        "relevance_score": round(float(relevance_score), 1),
        "coverage_score": round(float(coverage_score), 1),
        "evidence_score": round(float(evidence_score), 1),
        "citation_score": citation_score,
        "writing_quality_score": writing_score,
        "statistical_reliability_score": round(float(statistical_score), 1),
        "completeness_score": round(float(completeness_score), 1),
        "source_quality_score": float(source_quality_score),
        "methodological_transparency_score": float(methodological_transparency_score),
    }
    checks = {
        "citation_count": len(citation_numbers),
        "reference_count": len(reference_by_number),
        "invalid_citation_numbers": invalid_numbers,
        "duplicate_reference_numbers": duplicate_reference_numbers,
        "references_missing_url": references_missing_url,
        "source_quality_basis": source_quality_basis,
        "uncited_reference_numbers": uncited_references,
        "unlinked_citation_numbers": unlinked_citations,
        "checked_numerical_claims": checked_numeric,
        "unsupported_numerical_claims": unsupported_numeric,
        "uncited_numerical_claims": uncited_numeric,
        "topic_overlap": round(topic_overlap, 3),
        "word_count": word_count,
        "repetition": repeat,
        "insufficient_evidence_questions": insufficient_questions,
        "limitations_acknowledge_gaps": acknowledges_gaps,
    }
    return {
        "scores": scores,
        "issues": list(dict.fromkeys(issues)),
        "critical_failures": list(dict.fromkeys(critical)),
        "checks": checks,
    }


@dataclass
class ReportEvaluationOutcome:
    evaluation: dict[str, Any]
    passed: bool
    critical_failures: list[str] = field(default_factory=list)


def combine_evaluation(
    deterministic: dict[str, Any],
    llm_draft: ReportEvaluationDraft | None,
    *,
    threshold: float,
    attempt: int,
) -> ReportEvaluationOutcome:
    det = deterministic["scores"]
    critical = list(deterministic["critical_failures"])
    issues = list(deterministic["issues"])
    suggestions: list[str] = []

    if llm_draft is not None:
        final = {
            "relevance_score": round(0.5 * det["relevance_score"] + 0.5 * llm_draft.relevance_score, 1),
            "coverage_score": round(0.5 * det["coverage_score"] + 0.5 * llm_draft.coverage_score, 1),
            "evidence_score": round(0.4 * det["evidence_score"] + 0.6 * llm_draft.evidence_score, 1),
            "citation_score": det["citation_score"],
            "analytical_depth_score": float(llm_draft.analytical_depth_score),
            "consistency_score": float(llm_draft.consistency_score),
            "writing_quality_score": round(0.4 * det["writing_quality_score"] + 0.6 * llm_draft.writing_quality_score, 1),
            "statistical_reliability_score": det["statistical_reliability_score"],
            "completeness_score": round(0.6 * det["completeness_score"] + 0.4 * llm_draft.completeness_score, 1),
            "source_quality_score": round(0.5 * det["source_quality_score"] + 0.5 * llm_draft.source_quality_score, 1),
            "methodological_transparency_score": round(
                0.5 * det["methodological_transparency_score"] + 0.5 * llm_draft.methodological_transparency_score, 1
            ),
        }
        issues.extend(llm_draft.identified_issues)
        suggestions.extend(llm_draft.improvement_suggestions)
        evaluator = "deterministic+llm"
    else:
        final = {
            "relevance_score": det["relevance_score"],
            "coverage_score": det["coverage_score"],
            "evidence_score": det["evidence_score"],
            "citation_score": det["citation_score"],
            "analytical_depth_score": 60.0,
            "consistency_score": 60.0,
            "writing_quality_score": det["writing_quality_score"],
            "statistical_reliability_score": det["statistical_reliability_score"],
            "completeness_score": det["completeness_score"],
            "source_quality_score": det["source_quality_score"],
            "methodological_transparency_score": det["methodological_transparency_score"],
        }
        issues.append("LLM quality review was unavailable; deterministic checks were used.")
        evaluator = "deterministic"

    weights = {
        "relevance_score": 1.2,
        "coverage_score": 1.2,
        "evidence_score": 1.3,
        "citation_score": 1.5,
        "analytical_depth_score": 1.0,
        "consistency_score": 0.8,
        "writing_quality_score": 0.8,
        "statistical_reliability_score": 1.3,
        "completeness_score": 1.0,
        "source_quality_score": 1.0,
        "methodological_transparency_score": 0.8,
    }
    overall = round(
        sum(final[key] * weight for key, weight in weights.items()) / sum(weights.values()),
        1,
    )
    # LLM scores cannot prove factual correctness, but a very low independent review
    # signals weak depth or clarity and must send the draft back for revision.
    advisory_failed = False
    if llm_draft is not None:
        advisory_scores = [
            llm_draft.relevance_score,
            llm_draft.coverage_score,
            llm_draft.evidence_score,
            llm_draft.citation_score,
            llm_draft.analytical_depth_score,
            llm_draft.consistency_score,
            llm_draft.writing_quality_score,
            llm_draft.statistical_reliability_score,
            llm_draft.completeness_score,
        ]
        advisory_overall = sum(advisory_scores) / len(advisory_scores)
        if advisory_overall < 50.0:
            advisory_failed = True
            overall = min(overall, 60.0)
            issues.append(
                "Independent quality review scored the report below the acceptance range; revise depth, clarity and specificity."
            )
    passed = not critical and not advisory_failed and overall >= threshold
    if final["citation_score"] < 80.0 and "Citation integrity is below the acceptance threshold." not in critical:
        if not critical:
            issues.append("Citation integrity is below the acceptance threshold.")
        passed = False
    evaluation = {
        "overall_score": overall,
        **{key: round(float(value), 1) for key, value in final.items()},
        "identified_issues": list(dict.fromkeys(issues))[:20],
        "improvement_suggestions": list(dict.fromkeys(suggestions))[:12],
        "critical_failures": critical,
        "deterministic_checks": deterministic["checks"],
        "passed": passed,
        "attempt": attempt,
        "evaluator": evaluator,
    }
    return ReportEvaluationOutcome(evaluation=evaluation, passed=passed, critical_failures=critical)


class ReportQualityEvaluator:
    """LLM review layered on top of deterministic report checks."""

    def __init__(self, llm: StructuredLLM) -> None:
        self.llm = llm

    async def review(
        self,
        config: ResearchConfigSchema,
        draft: ReportDraft,
        references: list[dict[str, Any]],
        result: dict[str, Any],
        claims: list[dict[str, Any]],
    ) -> ReportEvaluationDraft | None:
        deterministic = deterministic_report_evaluation(draft, references, result, claims, config)
        try:
            return await self.llm.structured(
                ReportEvaluationDraft,
                system=REPORT_EVALUATOR_SYSTEM,
                user=report_evaluation_prompt(
                    config,
                    draft.model_dump(by_alias=True),
                    references,
                    deterministic,
                ),
            )
        except Exception as exc:  # noqa: BLE001 - deterministic checks still decide validity
            logger.warning("LLM report evaluation failed; deterministic checks remain authoritative: %s", exc)
            return None

    async def evaluate(
        self,
        config: ResearchConfigSchema,
        draft: ReportDraft,
        references: list[dict[str, Any]],
        result: dict[str, Any],
        claims: list[dict[str, Any]],
        *,
        attempt: int = 1,
        threshold: float = 65.0,
    ) -> ReportEvaluationOutcome:
        deterministic = deterministic_report_evaluation(draft, references, result, claims, config)
        llm_draft = await self.review(config, draft, references, result, claims)
        return combine_evaluation(deterministic, llm_draft, threshold=threshold, attempt=attempt)


__all__ = [
    "ReportEvaluationOutcome",
    "ReportQualityEvaluator",
    "combine_evaluation",
    "deterministic_report_evaluation",
    "repetition_metrics",
]
