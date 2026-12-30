"""Report quality evaluation: deterministic checks plus an LLM review.

Programmatic checks decide citation validity, reference integrity, numeric
traceability, numeric context, coverage, consistency, repetition and
completeness. LLM scores are advisory judgements and are capped by
deterministic findings, so an LLM cannot award a perfect score where a
deterministic check found a real problem.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.agents.references import find_duplicate_sources, normalize_title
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

SCORE_KEYS: tuple[str, ...] = (
    "relevance_score",
    "coverage_score",
    "evidence_score",
    "citation_score",
    "analytical_depth_score",
    "consistency_score",
    "writing_quality_score",
    "statistical_reliability_score",
    "completeness_score",
    "source_quality_score",
    "methodological_transparency_score",
)

DIMENSION_DEFINITIONS: list[tuple[str, str, str]] = [
    ("relevance_score", "topic_relevance", "Topic relevance"),
    ("coverage_score", "research_coverage", "Research coverage"),
    ("evidence_score", "evidence_quality", "Evidence quality"),
    ("citation_score", "citation_accuracy", "Citation accuracy"),
    ("analytical_depth_score", "analytical_depth", "Analytical depth"),
    ("statistical_reliability_score", "statistical_reliability", "Statistical reliability"),
    ("source_quality_score", "source_quality", "Source quality"),
    ("methodological_transparency_score", "methodological_transparency", "Methodological transparency"),
    ("consistency_score", "consistency", "Consistency"),
    ("completeness_score", "completeness", "Completeness"),
    ("writing_quality_score", "writing_quality", "Writing quality"),
]
DIMENSION_ALIASES: dict[str, str] = {}
for _score_key, _key, _label in DIMENSION_DEFINITIONS:
    DIMENSION_ALIASES[_key] = _key
    DIMENSION_ALIASES[_score_key] = _key
    DIMENSION_ALIASES[_key.replace("_", "")] = _key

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
CONTRADICTION_MARKERS = ("conflict", "contradict", "differ", "however", "mixed", "tension", "inconsistent", "whereas", "in contrast")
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
    evidence_text = " ".join(
        " ".join(
            str(item.get(key) or "")
            for key in (
                "claim",
                "supporting_text",
                "supportingText",
                "numerical_value",
                "numericalValue",
                "unit",
                "population_or_sample",
                "populationOrSample",
                "sample_size",
                "sampleSize",
                "comparison_group",
                "comparisonGroup",
                "methodology",
                "limitations",
            )
        )
        for item in (reference.get("evidence") or [])
        if isinstance(item, dict)
    )
    return " ".join(
        str(reference.get(key) or "")
        for key in ("title", "snippet", "extractedContent", "extracted_content", "content")
    ).replace(",", "").lower() + " " + evidence_text.replace(",", "").lower()


def _quantitative_tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for match in QUANTITATIVE_PATTERN.finditer(text or ""):
        for token in numeric_tokens(match.group(0)):
            if token not in tokens:
                tokens.append(token)
    return tokens


def _evidence_matches_token(evidence_items: list[dict[str, Any]], token: str) -> list[dict[str, Any]]:
    matched: list[dict[str, Any]] = []
    for item in evidence_items:
        haystack = " ".join(
            str(item.get(key) or "")
            for key in (
                "claim",
                "supporting_text",
                "supportingText",
                "numerical_value",
                "numericalValue",
            )
        ).replace(",", "")
        if token in haystack:
            matched.append(item)
    return matched


def _evidence_context_fields(item: dict[str, Any]) -> list[str]:
    present: list[str] = []
    if str(item.get("population_or_sample") or item.get("populationOrSample") or "").strip():
        present.append("population")
    if str(item.get("sample_size") or item.get("sampleSize") or "").strip():
        present.append("sample size")
    if str(item.get("methodology") or "").strip():
        present.append("methodology")
    if str(item.get("publication_date") or item.get("publicationDate") or "").strip():
        present.append("measurement period")
    if str(item.get("limitations") or "").strip():
        present.append("limitations")
    if str(item.get("unit") or "").strip():
        present.append("unit")
    return present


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


def _is_negated(text: str, start: int, end: int) -> bool:
    """True when a matched procedure is explicitly negated near the match."""
    prefix = text[max(0, start - 120):start].lower()
    suffix = text[end:end + 50].lower()
    negation = re.compile(
        r"\b(?:not|no|never|without|neither|nor|cannot|can't|doesn't|don't|didn't|wasn't|weren't|isn't|aren't|"
        r"does not|did not|was not|were not|is not|are not|rather than|instead of|excluding|except)\b"
    )
    return bool(negation.search(prefix) or negation.search(suffix))


def _methodology_failures(draft: ReportDraft, config: ResearchConfigSchema) -> list[str]:
    """Detect methodology statements that contradict the recorded workflow or search scope."""
    text = " ".join(
        normalize_whitespace(item)
        for item in list(draft.methodology.paragraphs) + list(draft.methodology.bullets)
        if normalize_whitespace(item)
    )
    failures: list[str] = []
    found: list[str] = []
    for pattern, label in UNPERFORMED_METHOD_PATTERNS:
        if any(not _is_negated(text, match.start(), match.end()) for match in pattern.finditer(text)):
            found.append(label)
    found = list(dict.fromkeys(found))
    if found:
        failures.append(
            "Methodology describes procedures that were not performed: " + ", ".join(found) + "."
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


def _dimension_detail(
    score_key: str,
    score: float,
    *,
    explanation: str,
    problems: list[str] | None = None,
    examples: list[str] | None = None,
    recommendations: list[str] | None = None,
    source: str = "deterministic",
) -> dict[str, Any]:
    definition = next((item for item in DIMENSION_DEFINITIONS if item[0] == score_key), None)
    return {
        "key": definition[1] if definition else score_key,
        "label": definition[2] if definition else score_key.replace("_", " ").title(),
        "score": round(float(score), 1),
        "explanation": explanation,
        "problems": list(dict.fromkeys(problems or [])),
        "examples": list(dict.fromkeys(examples or [])),
        "recommendations": list(dict.fromkeys(recommendations or [])),
        "source": source,
    }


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
    number_by_id: dict[int, str] = {}
    for index, reference in enumerate(references, start=1):
        number = int(reference.get("number") or index)
        reference_by_number[number] = reference
        source_id = str(reference.get("id") or "").strip()
        if source_id:
            number_by_id[number] = source_id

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
    section_text: dict[str, str] = {}
    for key, attribute in SECTION_FIELDS:
        section = getattr(draft, attribute)
        paragraphs = [normalize_whitespace(item) for item in section.paragraphs if normalize_whitespace(item)]
        bullets = [normalize_whitespace(item) for item in section.bullets if normalize_whitespace(item)]
        section_text[key] = " ".join(paragraphs + bullets)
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

    # Duplicate references (same id, canonical URL, DOI or full normalized title).
    duplicate_groups = find_duplicate_sources(list(reference_by_number.values()))
    duplicate_reference_numbers = sorted(
        {
            number
            for number, reference in reference_by_number.items()
            if str(reference.get("id") or "") in duplicate_groups[0]
        }
        if duplicate_groups[0]
        else set()
    )
    seen_reference_keys: dict[str, list[int]] = {}
    for number, reference in reference_by_number.items():
        for key in (
            str(reference.get("id") or "").strip().lower(),
            str(reference.get("url") or "").strip().lower().rstrip("/"),
            normalize_title(str(reference.get("title") or "")),
        ):
            if key and len(key) >= 4:
                seen_reference_keys.setdefault(key, []).append(number)
    for numbers in seen_reference_keys.values():
        if len(numbers) > 1:
            duplicate_reference_numbers = sorted(set(duplicate_reference_numbers) | set(numbers))
    if duplicate_reference_numbers:
        issues.append(f"Duplicate references detected at number(s): {duplicate_reference_numbers}.")

    references_missing_url = [
        number
        for number, reference in reference_by_number.items()
        if not str(reference.get("url") or "").strip().startswith(("http://", "https://"))
    ]
    if references_missing_url:
        issues.append(f"Reference(s) without a valid source URL: {references_missing_url}.")

    incomplete_reference_numbers = [
        number
        for number, reference in reference_by_number.items()
        if not str(reference.get("title") or "").strip()
        or str(reference.get("title") or "").strip().lower() in {"untitled source", "untitled"}
        or not str(reference.get("domain") or "").strip()
    ]
    if incomplete_reference_numbers:
        issues.append(
            f"Reference(s) with incomplete metadata (missing title or publisher domain): {incomplete_reference_numbers}."
        )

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

    # Numerical claims: token traceability plus recorded evidence context.
    unsupported_numeric: list[str] = []
    uncited_numeric: list[str] = []
    numeric_missing_context: list[str] = []
    numeric_without_evidence: list[str] = []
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
                continue
            # Context validation applies when references carry stored evidence records.
            cited_refs = [reference_by_number[number] for number in valid_cited]
            if all("evidence" in reference for reference in cited_refs):
                evidence_pool: list[dict[str, Any]] = []
                for reference in cited_refs:
                    evidence_pool.extend(item for item in (reference.get("evidence") or []) if isinstance(item, dict))
                matched: list[dict[str, Any]] = []
                for token in tokens:
                    matched.extend(_evidence_matches_token(evidence_pool, token))
                if not matched:
                    numeric_without_evidence.append(sentence[:160])
                    continue
                best_context = max((_evidence_context_fields(item) for item in matched), key=len, default=[])
                if len(best_context) < 2:
                    numeric_missing_context.append(sentence[:160])

    if uncited_numeric:
        samples = " | ".join(f'"{item}"' for item in uncited_numeric[:5])
        uncited_message = f"{len(uncited_numeric)} numerical claim(s) have no inline citation: {samples}"
        issues.append(uncited_message)
        critical.append(uncited_message)
    if unsupported_numeric:
        samples = " | ".join(f'"{item}"' for item in unsupported_numeric[:5])
        msg = f"{len(unsupported_numeric)} numerical claim(s) are not found in the cited source text: {samples}"
        issues.append(msg)
        critical.append(msg)
    if numeric_without_evidence:
        samples = " | ".join(f'"{item}"' for item in numeric_without_evidence[:5])
        issues.append(
            f"{len(numeric_without_evidence)} numerical claim(s) have a citation but no matching stored evidence record: {samples}"
        )
    if numeric_missing_context:
        samples = " | ".join(f'"{item}"' for item in numeric_missing_context[:5])
        issues.append(
            f"{len(numeric_missing_context)} numerical claim(s) lack recorded context "
            f"(population, sample, period, method, limitations or unit): {samples}"
        )
    statistical_score = max(
        0.0,
        100.0
        - 40.0 * len(unsupported_numeric)
        - 15.0 * len(uncited_numeric)
        - 15.0 * len(numeric_without_evidence)
        - 12.0 * len(numeric_missing_context),
    )
    if (numeric_without_evidence or numeric_missing_context) and statistical_score >= 100.0:
        statistical_score = 88.0

    # Topic relevance from real word overlap with topic + objectives.
    report_text = " ".join(text_parts)
    topic_terms = _terms(f"{config.topic} {config.objectives}")
    report_terms = _terms(report_text)
    topic_overlap = len(topic_terms & report_terms) / max(1, len(topic_terms)) if topic_terms else 0.0
    relevance_score = min(100.0, round(30.0 + topic_overlap * 90.0))
    if topic_overlap == 0.0:
        critical.append("Report text does not address the original research topic.")

    # Coverage: every coverage row and question finding is assessed.
    coverage_rows = result.get("coverage") or []
    coverage_scores: list[float] = []
    coverage_by_question = {str(item.get("questionId") or item.get("question_id")): item for item in coverage_rows}
    question_findings = result.get("questionFindings") or []
    findings_by_question = {str(item.get("questionId") or item.get("question_id")): item for item in question_findings}
    insufficient_questions: list[str] = []
    partial_questions: list[str] = []
    conflicting_questions: list[str] = []
    missing_question_findings: list[str] = []
    all_question_ids = list(dict.fromkeys(list(coverage_by_question.keys()) + list(findings_by_question.keys())))
    mapping = {
        "fully_supported": 100.0,
        "conflicting_evidence": 85.0,
        "partially_supported": 60.0,
        "insufficient_evidence": 25.0,
    }
    for question_id in all_question_ids:
        item = findings_by_question.get(question_id) or {}
        coverage = coverage_by_question.get(question_id) or {}
        status = str(coverage.get("status") or item.get("coverageStatus") or "")
        if question_id not in findings_by_question:
            missing_question_findings.append(question_id)
            coverage_scores.append(20.0 if status == "insufficient_evidence" else 35.0)
        elif status in mapping:
            coverage_scores.append(mapping[status])
        else:
            coverage_scores.append(90.0 if item.get("answered") else 35.0)
            if not item.get("answered"):
                status = "insufficient_evidence"
        if status == "insufficient_evidence":
            insufficient_questions.append(question_id)
        elif status == "partially_supported":
            partial_questions.append(question_id)
        elif status == "conflicting_evidence":
            conflicting_questions.append(question_id)
    if not all_question_ids:
        coverage_score = 60.0
        issues.append("Research coverage records are not available for this report.")
    else:
        coverage_score = round(sum(coverage_scores) / len(coverage_scores), 1)
    if missing_question_findings:
        issues.append(
            f"Research question(s) with no synthesized finding: {missing_question_findings}."
        )
        critical.append(
            f"Research question(s) with no synthesized finding: {missing_question_findings}."
        )
    if partial_questions:
        issues.append(
            f"Research question(s) only partially supported by independent evidence: {partial_questions}."
        )
    if insufficient_questions:
        issues.append(
            f"Research question(s) with insufficient evidence: {insufficient_questions}."
        )
    if conflicting_questions:
        issues.append(
            f"Research question(s) with conflicting evidence that must be presented as unresolved: {conflicting_questions}."
        )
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

    # Conclusion should reflect the actual findings.
    conclusion_text = section_text.get("conclusion", "")
    findings_text = " ".join(section_text.get(key, "") for key in ("findings", "analysis", "discussion"))
    conclusion_terms = _terms(conclusion_text)
    findings_terms = _terms(findings_text)
    conclusion_overlap = (
        len(conclusion_terms & findings_terms) / max(1, len(conclusion_terms)) if conclusion_terms else 0.0
    )
    conclusion_has_citation = bool(CITATION_PATTERN.search(conclusion_text))
    if not conclusion_has_citation:
        issues.append("Conclusion has no inline citation to link it to the evidence.")
    if findings_terms and conclusion_overlap < 0.2:
        issues.append("Conclusion has little overlap with the validated findings; check that it reflects them.")

    # Repetition / writing quality.
    repeat = repetition_metrics(draft)
    writing_score = max(15.0, round(100.0 - repeat["repetition_ratio"] * 100.0))
    if repeat["repetition_ratio"] >= 0.35:
        issues.append("Report has repeated sentences or paragraphs across sections.")

    # Consistency: contradictions from the synthesis must be reflected in the report.
    contradictions = result.get("contradictions") or []
    analysis_discussion = (section_text.get("analysis", "") + " " + section_text.get("discussion", "")).lower()
    contradiction_reflected = any(marker in analysis_discussion for marker in CONTRADICTION_MARKERS)
    consistency_score = 100.0
    if contradictions and not contradiction_reflected:
        issues.append(
            f"{len(contradictions)} contradiction(s) were identified in synthesis but are not discussed in the analysis or discussion."
        )
        consistency_score = 75.0
    if conclusion_overlap < 0.2 and findings_terms:
        consistency_score = min(consistency_score, 70.0)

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
    if uncited_numeric or unsupported_numeric or unlinked_citations:
        evidence_score = min(evidence_score, 85.0)

    # Source quality: credibility of cited sources plus verification status.
    credibility_values = [
        float(reference["credibilityScore"])
        for reference in reference_by_number.values()
        if isinstance(reference.get("credibilityScore"), (int, float))
    ]
    verification_statuses = [
        str(reference.get("verificationStatus") or "unverified").strip().lower()
        for reference in reference_by_number.values()
    ]
    verified_cited = sum(1 for status in verification_statuses if status == "verified")
    partially_cited = sum(1 for status in verification_statuses if status == "partially_verified")
    unverified_cited = max(0, len(verification_statuses) - verified_cited - partially_cited)
    domains = {
        str(reference.get("domain") or "").strip().lower()
        for reference in reference_by_number.values()
        if str(reference.get("domain") or "").strip()
    }
    if credibility_values:
        base_source_quality = sum(credibility_values) / len(credibility_values)
        source_quality_basis = (
            f"Mean screening credibility of {len(credibility_values)} cited source(s); automated screening, not verified ratings. "
            f"Verification: {verified_cited} verified, {partially_cited} partially verified, {unverified_cited} unverified/unknown."
        )
    else:
        base_source_quality = 60.0
        source_quality_basis = "Source credibility scores were not recorded for these references; neutral fallback used."
    source_quality_score = base_source_quality
    if references:
        if unverified_cited > 0:
            source_quality_score = min(source_quality_score, 78.0)
        elif partially_cited > 0:
            source_quality_score = min(source_quality_score, 88.0)
        if len(reference_by_number) > 1 and len(domains) == 1:
            source_quality_score = min(source_quality_score, 80.0)
    source_quality_score = round(max(0.0, min(100.0, source_quality_score)), 1)
    if unverified_cited > 0:
        issues.append(
            f"{unverified_cited} cited source(s) are not fully verified by page accessibility and readable content."
        )
    if len(reference_by_number) > 1 and len(domains) == 1:
        issues.append("All cited references come from one publisher domain; independent corroboration is limited.")

    # Methodological transparency: methodology names the recorded process steps.
    methodology_text = " ".join(
        normalize_whitespace(item)
        for item in list(draft.methodology.paragraphs) + list(draft.methodology.bullets)
    ).lower()
    process_markers = ("search", "verif", "screen", "evidence", "citation", "workflow", "question", "synthes")
    marker_hits = sum(1 for marker in process_markers if marker in methodology_text)
    methodological_transparency_score = round(min(95.0, 40.0 + marker_hits * 8.0), 1) if methodology_text else 0.0
    if marker_hits < 3:
        issues.append("Methodology section gives limited detail about the recorded research process.")
    if methodology_failures:
        methodological_transparency_score = min(methodological_transparency_score, 40.0)

    if not critical and word_count >= min_words:
        completeness_score = 100.0
    elif word_count < min_words:
        completeness_score = round(min(85.0, max(30.0, 100.0 * word_count / max(1, min_words))), 1)
    else:
        completeness_score = 55.0
    if word_count < 150:
        issues.append("Report is very short relative to a complete research report.")
    if missing_question_findings:
        completeness_score = min(completeness_score, 70.0)

    citation_score = 100.0
    citation_score -= 45.0 * len(invalid_numbers) + 45.0 * bool(unknown_reference_ids)
    citation_score -= min(30.0, 10.0 * len(unlinked_citations))
    if duplicate_reference_numbers:
        citation_score -= 10.0
        citation_score = min(citation_score, 90.0)
    if uncited_references:
        citation_score = min(citation_score, 90.0)
    if incomplete_reference_numbers:
        citation_score -= 10.0
        citation_score = min(citation_score, 90.0)
    if references_missing_url:
        citation_score -= 15.0
        citation_score = min(citation_score, 85.0)
    if not citation_numbers or not references:
        citation_score = 0.0
    citation_score = max(0.0, round(citation_score, 1))

    scores = {
        "relevance_score": round(float(relevance_score), 1),
        "coverage_score": round(float(coverage_score), 1),
        "evidence_score": round(float(evidence_score), 1),
        "citation_score": citation_score,
        "analytical_depth_score": 60.0,
        "consistency_score": round(float(consistency_score), 1),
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
        "duplicate_groups": duplicate_groups[1],
        "references_missing_url": references_missing_url,
        "incomplete_reference_numbers": incomplete_reference_numbers,
        "source_quality_basis": source_quality_basis,
        "cited_verification_verified": verified_cited,
        "cited_verification_partially": partially_cited,
        "cited_verification_unverified": unverified_cited,
        "unique_cited_domains": len(domains),
        "uncited_reference_numbers": uncited_references,
        "unlinked_citation_numbers": unlinked_citations,
        "checked_numerical_claims": checked_numeric,
        "unsupported_numerical_claims": unsupported_numeric,
        "uncited_numerical_claims": uncited_numeric,
        "numerical_claims_missing_evidence": numeric_without_evidence,
        "numerical_claims_missing_context": numeric_missing_context,
        "topic_overlap": round(topic_overlap, 3),
        "word_count": word_count,
        "repetition": repeat,
        "partially_supported_questions": partial_questions,
        "conflicting_evidence_questions": conflicting_questions,
        "insufficient_evidence_questions": insufficient_questions,
        "missing_question_findings": missing_question_findings,
        "limitations_acknowledge_gaps": acknowledges_gaps,
        "conclusion_overlap": round(conclusion_overlap, 3),
        "contradictions_in_synthesis": len(contradictions),
        "contradictions_reflected": bool(contradiction_reflected),
    }

    # Dimension-specific explanations, problems, examples and recommendations.
    dimension_details = [
        _dimension_detail(
            "relevance_score",
            scores["relevance_score"],
            explanation=f"Topic and objective term overlap is {round(topic_overlap * 100)}%.",
            problems=[] if topic_overlap > 0 else ["Report text does not address the original topic."],
            recommendations=[] if topic_overlap >= 0.35 else ["Connect each section more directly to the topic and objectives."],
        ),
        _dimension_detail(
            "coverage_score",
            scores["coverage_score"],
            explanation=(
                f"Coverage from stored evidence: {len(all_question_ids)} question(s) checked; "
                f"partial={len(partial_questions)}, conflicting={len(conflicting_questions)}, "
                f"insufficient={len(insufficient_questions)}, missing findings={len(missing_question_findings)}."
            ),
            problems=[
                *( [f"Partially supported: {partial_questions}."] if partial_questions else [] ),
                *( [f"Conflicting evidence: {conflicting_questions}."] if conflicting_questions else [] ),
                *( [f"Insufficient evidence: {insufficient_questions}."] if insufficient_questions else [] ),
                *( [f"No synthesized finding: {missing_question_findings}."] if missing_question_findings else [] ),
                *([] if not insufficient_questions or acknowledges_gaps else ["Limitations do not acknowledge the gaps."]),
            ],
            examples=missing_question_findings[:3],
            recommendations=[]
            if not (partial_questions or conflicting_questions or insufficient_questions or missing_question_findings)
            else ["Address every question and state clearly where evidence is partial, missing or conflicting."],
        ),
        _dimension_detail(
            "evidence_score",
            scores["evidence_score"],
            explanation=f"{linked_refs} of {len(reference_by_number)} references map to verified claims in stored evidence.",
            problems=[m for m in [unlinked_message] if m] if unlinked_citations else [],
            recommendations=[] if linked_refs == len(reference_by_number) and reference_by_number else ["Map each cited reference to a verified claim."],
        ),
        _dimension_detail(
            "citation_score",
            citation_score,
            explanation=(
                f"{len(citation_numbers)} inline citation(s) across {len(reference_by_number)} reference(s); "
                f"invalid={invalid_numbers}, unlinked={unlinked_citations}, duplicates={duplicate_reference_numbers}, "
                f"uncited references={len(uncited_references)}."
            ),
            problems=[
                *( [f"Citation numbers outside the reference list: {invalid_numbers}."] if invalid_numbers else [] ),
                *( [f"References with no stored source record: {unknown_reference_ids}."] if unknown_reference_ids else [] ),
                *( [f"Cited references not linked to verified claims: {unlinked_citations}."] if unlinked_citations else [] ),
                *( [f"Duplicate reference numbers: {duplicate_reference_numbers}."] if duplicate_reference_numbers else [] ),
                *( [f"Incomplete metadata at reference numbers: {incomplete_reference_numbers}."] if incomplete_reference_numbers else [] ),
                *( [f"Invalid source URLs at reference numbers: {references_missing_url}."] if references_missing_url else [] ),
                *( [f"Listed but never cited references: {uncited_references}."] if uncited_references else [] ),
            ],
            examples=[f"Reference numbers: {sorted(reference_by_number)[:5]}"],
            recommendations=[]
            if citation_score == 100.0
            else ["Fix broken or unlinked citations, remove uncited references, and complete missing reference metadata."],
        ),
        _dimension_detail(
            "analytical_depth_score",
            scores["analytical_depth_score"],
            explanation="Deterministic checks cannot measure analytical depth; this score comes from the LLM review.",
            recommendations=["Compare, interpret and synthesize evidence beyond summarizing sources."],
        ),
        _dimension_detail(
            "statistical_reliability_score",
            scores["statistical_reliability_score"],
            explanation=(
                f"Checked {checked_numeric} numerical claim(s): uncited={len(uncited_numeric)}, "
                f"not in source text={len(unsupported_numeric)}, no evidence record={len(numeric_without_evidence)}, "
                f"missing context={len(numeric_missing_context)}."
            ),
            problems=[
                *( [f"{len(unsupported_numeric)} numerical claim(s) not found in cited source text."] if unsupported_numeric else [] ),
                *( [f"{len(uncited_numeric)} numerical claim(s) have no inline citation."] if uncited_numeric else [] ),
                *( [f"{len(numeric_without_evidence)} numerical claim(s) have no matching stored evidence record."] if numeric_without_evidence else [] ),
                *( [f"{len(numeric_missing_context)} numerical claim(s) lack recorded context."] if numeric_missing_context else [] ),
            ],
            examples=(unsupported_numeric + uncited_numeric + numeric_without_evidence + numeric_missing_context)[:3],
            recommendations=[]
            if statistical_score == 100.0
            else ["Add population, sample size, period, method and limitations for each statistical claim, or remove the number."],
        ),
        _dimension_detail(
            "source_quality_score",
            source_quality_score,
            explanation=source_quality_basis,
            problems=[
                *( [f"{unverified_cited} cited source(s) are unverified or have unknown verification status."] if unverified_cited else [] ),
                *( [f"{partially_cited} cited source(s) are only partially verified."] if partially_cited and not unverified_cited else [] ),
                *( ["All cited references come from one publisher domain."] if len(reference_by_number) > 1 and len(domains) == 1 else [] ),
            ],
            recommendations=[]
            if references and unverified_cited == 0 and len(domains) > 1
            else ["Prefer verified sources and independent publishers; do not treat repeated items from one publisher as independent."],
        ),
        _dimension_detail(
            "methodological_transparency_score",
            methodological_transparency_score,
            explanation=f"Methodology mentions {marker_hits} recorded process signal(s).",
            problems=[*methodology_failures]
            if methodology_failures
            else ([] if marker_hits >= 3 else ["Methodology gives limited detail about the recorded process."]),
            recommendations=[] if marker_hits >= 3 and not methodology_failures else ["Describe only the procedures actually performed: search, verification, screening, evidence extraction, coverage checks and validation."],
        ),
        _dimension_detail(
            "consistency_score",
            consistency_score,
            explanation=(
                f"Contradictions in synthesis: {len(contradictions)}; reflected in analysis/discussion: {bool(contradiction_reflected) if contradictions else 'not applicable'}. "
                f"Conclusion overlap with findings: {round(conclusion_overlap * 100)}%."
            ),
            problems=[
                *(["Synthesis contradictions are not discussed in the analysis or discussion."] if contradictions and not contradiction_reflected else []),
                *(["Conclusion does not reflect the findings."] if findings_terms and conclusion_overlap < 0.2 else []),
            ],
            recommendations=[]
            if consistency_score == 100.0
            else ["Discuss contradictions explicitly and make the conclusion follow the validated findings."],
        ),
        _dimension_detail(
            "completeness_score",
            completeness_score,
            explanation=f"{word_count} words; minimum for {config.depth} depth is {min_words}. Required sections present: {11 - sum(1 for item in critical if item.startswith('Missing or empty required section'))}/11.",
            problems=[] if completeness_score >= 90 else ["Some required sections are missing, too short or lack question findings."],
            recommendations=[] if completeness_score >= 90 else ["Complete every required section and cover all research questions."],
        ),
        _dimension_detail(
            "writing_quality_score",
            scores["writing_quality_score"],
            explanation=f"Repetition ratio {repeat['repetition_ratio']}; duplicate sentences={repeat['duplicate_sentence_count']}; repeated paragraphs across sections={repeat['repeated_paragraphs_across_sections']}.",
            problems=[] if repeat["repetition_ratio"] < 0.35 else ["Repeated sentences or paragraphs across sections."],
            recommendations=[] if repeat["repetition_ratio"] < 0.35 else ["Remove repeated text; make each section add distinct content."],
        ),
    ]
    return {
        "scores": scores,
        "issues": list(dict.fromkeys(issues)),
        "critical_failures": list(dict.fromkeys(critical)),
        "checks": checks,
        "dimension_details": dimension_details,
    }


@dataclass
class ReportEvaluationOutcome:
    evaluation: dict[str, Any]
    passed: bool
    critical_failures: list[str] = field(default_factory=list)


def _affected_sections(issue: str) -> list[str]:
    lowered = issue.lower()
    mapping = [
        (("method",), "methodology"),
        (("citation", "reference", "duplicate", "metadata", "url"), "references"),
        (("numerical", "statistical", "number", "context"), "findings"),
        (("coverage", "question", "insufficient", "partial"), "limitations"),
        (("conclusion",), "conclusion"),
        (("repetition", "repeated", "writing"), "all sections"),
        (("contradiction", "consistent", "consistency"), "analysis"),
    ]
    sections: list[str] = []
    for markers, section in mapping:
        if any(marker in lowered for marker in markers) and section not in sections:
            sections.append(section)
    return sections or ["report"]


def _build_revision_priority(
    critical: list[str],
    major: list[str],
    minor: list[str],
    suggestions: list[str],
) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    priority = 1
    used_suggestions: set[str] = set()

    def add(severity: str, issue: str, preferred: str | None = None) -> None:
        nonlocal priority
        recommendation = ""
        if preferred and preferred not in used_suggestions:
            recommendation = preferred
            used_suggestions.add(preferred)
        else:
            for suggestion in suggestions:
                if suggestion not in used_suggestions:
                    recommendation = suggestion
                    used_suggestions.add(suggestion)
                    break
        if not recommendation:
            recommendation = {
                "critical": "Fix this issue before the report is treated as complete.",
                "major": "Revise the affected content using only stored evidence.",
                "minor": "Improve clarity or presentation without changing factual claims.",
            }[severity]
        actions.append(
            {
                "priority": priority,
                "severity": severity,
                "issue": issue,
                "recommended_change": recommendation,
                "affected_sections": _affected_sections(issue),
            }
        )
        priority += 1

    for issue in critical:
        add("critical", issue)
    for issue in major:
        add("major", issue)
    for issue in minor:
        add("minor", issue)
    return actions[:10]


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
    llm_major: list[str] = []
    llm_minor: list[str] = []
    strengths: list[str] = []
    weaknesses: list[str] = []

    if llm_draft is not None:
        final = {
            "relevance_score": round(0.5 * det["relevance_score"] + 0.5 * llm_draft.relevance_score, 1),
            "coverage_score": round(0.5 * det["coverage_score"] + 0.5 * llm_draft.coverage_score, 1),
            "evidence_score": round(0.4 * det["evidence_score"] + 0.6 * llm_draft.evidence_score, 1),
            "citation_score": det["citation_score"],
            "analytical_depth_score": float(llm_draft.analytical_depth_score),
            "consistency_score": round(0.5 * det["consistency_score"] + 0.5 * llm_draft.consistency_score, 1),
            "writing_quality_score": round(0.4 * det["writing_quality_score"] + 0.6 * llm_draft.writing_quality_score, 1),
            "statistical_reliability_score": det["statistical_reliability_score"],
            "completeness_score": round(0.6 * det["completeness_score"] + 0.4 * llm_draft.completeness_score, 1),
            "source_quality_score": round(0.5 * det["source_quality_score"] + 0.5 * llm_draft.source_quality_score, 1),
            "methodological_transparency_score": round(
                0.5 * det["methodological_transparency_score"] + 0.5 * llm_draft.methodological_transparency_score, 1
            ),
        }
        # Deterministic findings are authoritative for integrity dimensions:
        # the LLM cannot lift a capped score above the deterministic result.
        for key in (
            "coverage_score",
            "citation_score",
            "statistical_reliability_score",
            "source_quality_score",
            "evidence_score",
            "methodological_transparency_score",
            "consistency_score",
        ):
            if det[key] < 100.0:
                final[key] = min(final[key], det[key])
        issues.extend(llm_draft.identified_issues)
        issues.extend(llm_draft.major_issues)
        critical.extend(llm_draft.critical_issues)
        llm_major.extend(llm_draft.major_issues)
        llm_minor.extend(llm_draft.minor_issues)
        suggestions.extend(llm_draft.improvement_suggestions)
        strengths.extend(llm_draft.strengths)
        weaknesses.extend(llm_draft.weaknesses)
        evaluator = "deterministic+llm"
    else:
        final = {
            "relevance_score": det["relevance_score"],
            "coverage_score": det["coverage_score"],
            "evidence_score": det["evidence_score"],
            "citation_score": det["citation_score"],
            "analytical_depth_score": det.get("analytical_depth_score", 60.0),
            "consistency_score": det.get("consistency_score", 60.0),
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

    critical = list(dict.fromkeys(critical))
    # Deterministic issues are prioritised as major unless they are already critical.
    major = list(dict.fromkeys([item for item in issues if item not in critical]))
    minor = list(dict.fromkeys(llm_minor))
    weaknesses_all = list(dict.fromkeys(weaknesses + [item for item in major if item not in llm_minor][:6]))
    strengths_all = list(dict.fromkeys(strengths))
    if not strengths_all:
        checks = deterministic.get("checks") or {}
        if final["citation_score"] == 100.0:
            strengths_all.append("All inline citations resolve to stored references and verified claims.")
        if checks.get("insufficient_evidence_questions") == [] and checks.get("partially_supported_questions") == []:
            strengths_all.append("Every research question is supported by stored evidence.")
        if checks.get("cited_verification_unverified") == 0 and checks.get("reference_count"):
            strengths_all.append("All cited sources passed page verification.")
        if (checks.get("repetition") or {}).get("repetition_ratio", 1) < 0.1:
            strengths_all.append("Report sections contain little repeated text.")

    # Merge deterministic dimension details with LLM dimension feedback.
    details = [dict(item) for item in (deterministic.get("dimension_details") or [])]
    detail_by_key = {item["key"]: item for item in details}
    if llm_draft is not None:
        for feedback in llm_draft.dimension_feedback:
            key = DIMENSION_ALIASES.get(feedback.dimension.strip().lower().replace(" ", "_"))
            if not key or key not in detail_by_key:
                continue
            detail = detail_by_key[key]
            if feedback.explanation:
                detail["explanation"] = feedback.explanation
            detail["problems"] = list(dict.fromkeys(list(detail.get("problems") or []) + list(feedback.problems)))
            detail["examples"] = list(dict.fromkeys(list(detail.get("examples") or []) + list(feedback.examples)))
            detail["recommendations"] = list(
                dict.fromkeys(list(detail.get("recommendations") or []) + list(feedback.recommendations))
            )
            detail["source"] = "deterministic+llm"
    # Keep detail scores aligned with final calibrated scores.
    for score_key, key, _label in DIMENSION_DEFINITIONS:
        detail = detail_by_key.get(key)
        if detail is not None:
            detail["score"] = round(float(final[score_key]), 1)

    revision_priority = _build_revision_priority(
        critical,
        [item for item in major if item not in minor],
        minor,
        suggestions,
    )
    findings = {
        "critical": critical,
        "major": [item for item in major if item not in minor and item not in critical],
        "minor": minor,
    }
    evaluation = {
        "overall_score": overall,
        **{key: round(float(value), 1) for key, value in final.items()},
        "identified_issues": list(dict.fromkeys(issues))[:20],
        "improvement_suggestions": list(dict.fromkeys(suggestions))[:12],
        "critical_failures": critical,
        "strengths": strengths_all[:8],
        "weaknesses": weaknesses_all[:10],
        "findings": findings,
        "dimension_details": details,
        "revision_priority": revision_priority,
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
                    result=result,
                    claims=claims,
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
    "DIMENSION_DEFINITIONS",
    "ReportEvaluationOutcome",
    "ReportQualityEvaluator",
    "combine_evaluation",
    "deterministic_report_evaluation",
    "repetition_metrics",
]
