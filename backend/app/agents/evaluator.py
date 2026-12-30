"""Source evaluation: transparent heuristic screening blended with LLM judgement."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any

from app.llm.model import StructuredLLM
from app.llm.prompts import EVALUATOR_SYSTEM, evaluator_prompt
from app.schemas.planning import ResearchConfigSchema
from app.schemas.source import (
    LLMSourceJudgement,
    SourceEvaluation,
    SourceEvaluationBatch,
)
from app.utils.text import domain_of

logger = logging.getLogger(__name__)

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "about", "what", "which", "how", "are",
    "was", "were", "will", "can", "could", "should", "would", "their", "there", "have", "has", "been",
    "being", "between", "among", "than", "then", "also", "more", "most", "less", "over", "under", "does",
    "not", "but", "its", "our", "your", "you", "they", "them", "these", "those", "may", "might", "must",
    "which", "when", "where", "why", "who", "whom", "whose", "a", "an", "of", "to", "in", "on", "by", "or",
    "as", "at", "is", "be", "it", "if", "we", "us", "i",
}

SCREENING_THRESHOLD = 45.0
MIN_CONTENT_CHARS = 80

ACADEMIC_DOMAINS = {
    "arxiv.org", "nature.com", "science.org", "sciencedirect.com", "springer.com", "link.springer.com",
    "wiley.com", "ieee.org", "acm.org", "pubmed.ncbi.nlm.nih.gov", "ncbi.nlm.nih.gov", "ssrn.com",
    "tandfonline.com", "sagepub.com", "oup.com", "cambridge.org", "jstor.org", "mdpi.com",
    "frontiersin.org", "plos.org", "cell.com",
}
GOVERNMENT_SUFFIXES = (".gov", ".gov.uk", ".europa.eu", ".gov.au", ".gc.ca", ".int")
HIGH_AUTHORITY_NEWS = {
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk", "ft.com", "economist.com", "nytimes.com",
    "wsj.com", "bloomberg.com", "theguardian.com", "financialtimes.com",
}
INDUSTRY_ANALYST = {
    "mckinsey.com", "hbr.org", "gartner.com", "forrester.com", "deloitte.com", "pwc.com", "kpmg.com",
    "ey.com", "accenture.com", "bcg.com", "bain.com", "statista.com", "idc.com",
}
THINK_TANKS = {
    "sloanreview.mit.edu", "brookings.edu", "cfr.org", "carnegieendowment.org", "chathamhouse.org",
    "weforum.org", "oecd.org", "rand.org", "pewresearch.org", "urban.org", "piie.com",
}
LOW_QUALITY_DOMAINS = {
    "reddit.com", "quora.com", "pinterest.com", "facebook.com", "x.com", "twitter.com", "tiktok.com",
    "medium.com", "substack.com", "blogspot.com", "wordpress.com", "wixsite.com",
    "linkedin.com", "community.nasscom.in", "glassdoor.com", "indeed.com",
}
LEVEL_RANK = {"low": 0, "medium": 1, "high": 2}


SOURCE_CLASS_LABELS = {
    "academic_research": "Academic research",
    "institutional_publication": "Institutional publication",
    "industry_report": "Industry report",
    "news_article": "News article",
    "opinion_piece": "Opinion piece or personal blog",
    "other": "Other source",
}


def _matches(host: str, markers: set[str]) -> bool:
    return any(host == marker or host.endswith("." + marker) for marker in markers)


def classify_source_class(host: str, source_type: str = "other") -> str:
    """Transparent source-quality class from the domain and declared type."""
    host = (host or "").lower()
    if _matches(host, ACADEMIC_DOMAINS) or host.endswith(".edu") or ".ac." in host:
        return "academic_research"
    if host.endswith(GOVERNMENT_SUFFIXES) or host in {"europa.eu", "un.org", "worldbank.org", "imf.org", "who.int"}:
        return "institutional_publication"
    if _matches(host, INDUSTRY_ANALYST):
        return "industry_report"
    if _matches(host, HIGH_AUTHORITY_NEWS):
        return "news_article"
    if _matches(host, LOW_QUALITY_DOMAINS):
        return "opinion_piece"
    if host.endswith(".org") or host.endswith(".int"):
        return "institutional_publication"
    if source_type == "news":
        return "news_article"
    if source_type == "industry":
        return "industry_report"
    if source_type == "academic":
        return "academic_research"
    if source_type == "government":
        return "institutional_publication"
    if source_type == "expert":
        return "opinion_piece"
    return "other"


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z][a-z0-9\-]{2,}", (text or "").lower()) if token not in STOPWORDS}


def _recency_score(published: datetime | None) -> tuple[float, str | None]:
    if published is None:
        return 55.0, "No publication date found"
    now = datetime.now(timezone.utc)
    aware = published if published.tzinfo else published.replace(tzinfo=timezone.utc)
    age_days = max(0, (now - aware).days)
    if age_days <= 365:
        return 100.0, f"Published within the last year ({aware.date().isoformat()})"
    if age_days <= 365 * 3:
        return 78.0, f"Published within the last 3 years ({aware.date().isoformat()})"
    if age_days <= 365 * 5:
        return 52.0, f"Published 3–5 years ago ({aware.date().isoformat()})"
    return 28.0, f"Publication date is over 5 years old ({aware.date().isoformat()})"


def _domain_authority(domain: str) -> tuple[float, str, list[str], list[str]]:
    host = (domain or "").lower()
    signals: list[str] = []
    concerns: list[str] = []
    if not host or host == "unknown":
        return 35.0, "low", signals, ["Unknown source domain"]
    if _matches(host, ACADEMIC_DOMAINS) or host.endswith(".edu") or ".ac." in host:
        signals.append(f"Academic or peer-review domain ({host})")
        return 92.0, "high", signals, concerns
    if host.endswith(GOVERNMENT_SUFFIXES) or host in {"europa.eu", "un.org", "worldbank.org", "imf.org", "who.int"}:
        signals.append(f"Government or intergovernmental domain ({host})")
        return 95.0, "high", signals, concerns
    if _matches(host, HIGH_AUTHORITY_NEWS):
        signals.append(f"Established news organization ({host})")
        return 80.0, "medium", signals, concerns
    if _matches(host, INDUSTRY_ANALYST):
        signals.append(f"Professional research or advisory publisher ({host})")
        concerns.append("Consultancy or vendor-affiliated research can have commercial interests")
        return 72.0, "medium", signals, concerns
    if _matches(host, THINK_TANKS):
        signals.append(f"Research institute or policy organization ({host})")
        return 78.0, "medium", signals, concerns
    if _matches(host, LOW_QUALITY_DOMAINS):
        signals.append(f"Community or self-published platform ({host})")
        concerns.append("User-generated or self-published content has limited editorial review")
        return 32.0, "low", signals, concerns
    if host.endswith(".org"):
        signals.append(f"Organization domain ({host})")
        return 60.0, "medium", signals, concerns
    concerns.append("Domain authority is not established in the screening list")
    return 52.0, "medium", signals, concerns


def heuristic_evaluation(
    source: dict[str, Any],
    config: ResearchConfigSchema,
    *,
    question_terms: set[str] | None = None,
) -> dict[str, Any]:
    """Deterministic, explainable baseline screening independent of any LLM."""
    title = str(source.get("title") or "")
    snippet = str(source.get("snippet") or "")
    extracted = str(source.get("extracted_content") or "")
    text = f"{title} {snippet} {extracted}"
    host = str(source.get("domain") or domain_of(str(source.get("url") or "")))

    query_terms = question_terms or _tokens(f"{config.topic} {config.objectives}")
    text_terms = _tokens(text)
    overlap = len(query_terms & text_terms) / max(1, len(query_terms)) if query_terms else 0.0
    phrase_bonus = 0.0
    topic_phrase = config.topic.lower()
    if topic_phrase and topic_phrase in text.lower():
        phrase_bonus = 0.1
    heuristic_relevance = min(100.0, 28.0 + (overlap + phrase_bonus) * 72.0)

    authority_score, authority_level, signals, concerns = _domain_authority(host)
    recency, recency_note = _recency_score(source.get("published_date") if isinstance(source.get("published_date"), datetime) else None)
    if recency_note and "No publication date" in recency_note:
        concerns.append(recency_note)
    elif recency_note:
        signals.append(recency_note)

    url = str(source.get("url") or "")
    indicator_points = 0.0
    if url.lower().startswith("https://"):
        indicator_points += 5
        signals.append("Served over HTTPS")
    if source.get("author"):
        indicator_points += 10
        signals.append(f"Author identified ({str(source['author'])[:80]})")
    else:
        concerns.append("Author not identified in extracted metadata")
    content_length = len(extracted.strip())
    if content_length >= 1500:
        indicator_points += 15
        signals.append(f"Substantial extracted text ({content_length:,} characters)")
    elif content_length >= 500:
        indicator_points += 10
        signals.append(f"Extracted text available ({content_length:,} characters)")
    elif content_length >= MIN_CONTENT_CHARS:
        indicator_points += 5
        concerns.append(f"Limited extracted text ({content_length} characters)")
    else:
        concerns.append("Little or no extractable text")
    credibility_score = round(0.58 * authority_score + 0.14 * recency + 0.28 * (indicator_points * 2.2), 1)
    credibility_score = max(0.0, min(100.0, credibility_score))
    if credibility_score >= 75:
        level = "high"
    elif credibility_score >= 50:
        level = "medium"
    else:
        level = "low"

    source_type = str(source.get("source_type") or "other")
    if config.source_types and source_type in config.source_types:
        signals.append(f"Source type matches brief preference ({source_type})")
    elif source_type != "other":
        concerns.append(f"Source type ({source_type}) is outside the preferred list")

    # Explicit criteria are stored separately; a single credibility score is not enough.
    lowered = text.lower()
    method_markers = (
        "method", "methodology", "sample", "survey", "data", "experiment", "participants",
        "analysis", "dataset", "statistical", "respondents", "measured", "study",
    )
    method_hits = sum(1 for marker in method_markers if marker in lowered)
    methodological_score = min(95.0, 35.0 + method_hits * 10.0)
    methodological_basis = (
        f"Mentions {method_hits} methodological signal(s) in available text; this is a text heuristic, not peer review."
        if method_hits
        else "Little methodological detail is visible in the available text."
    )
    if method_hits == 0:
        concerns.append("Methodological transparency is limited in the available text")

    if _matches(host, LOW_QUALITY_DOMAINS):
        independence_score = 40.0
        conflict_score = 55.0
        independence_basis = "User-generated or self-published platform; editorial independence is unclear."
        conflict_basis = "No clear conflict of interest, but limited editorial oversight."
    elif _matches(host, INDUSTRY_ANALYST) or host in {"microsoft.com", "google.com", "aws.amazon.com", "ibm.com"}:
        independence_score = 55.0
        conflict_score = 45.0
        independence_basis = "Consultancy, analyst or vendor-affiliated publisher; commercial interests may shape emphasis."
        conflict_basis = "Potential commercial or institutional interest; lower score means stronger potential conflict."
    elif (
        _matches(host, ACADEMIC_DOMAINS)
        or host.endswith(GOVERNMENT_SUFFIXES)
        or _matches(host, THINK_TANKS)
        or host.endswith(".edu")
        or ".ac." in host
    ):
        independence_score = 85.0
        conflict_score = 88.0
        independence_basis = "Academic, government, intergovernmental or policy-research publisher; funding is not verified."
        conflict_basis = "No evident commercial interest from metadata; funding not verified."
    else:
        independence_score = 60.0
        conflict_score = 60.0
        independence_basis = "Publisher independence is not established from available metadata."
        conflict_basis = "Potential conflicts of interest are not established from available metadata."

    numeric_hits = len(re.findall(r"\d+(?:\.\d+)?\s*(?:%|percent|million|billion)", lowered))
    evidence_quality_score = min(
        100.0,
        max(0.0, 30.0 + min(40.0, content_length / 80.0) + min(20.0, numeric_hits * 5.0) + (10.0 if source.get("author") else 0.0)),
    )
    evidence_basis = (
        f"{content_length:,} characters of extracted text, {numeric_hits} quantitative mention(s), "
        f"author {'present' if source.get('author') else 'not found'}."
    )

    criteria = {
        "relevance": {
            "score": round(heuristic_relevance, 1),
            "basis": f"{round(overlap * 100)}% topic/objective term overlap with available text.",
            "basis_type": "heuristic",
        },
        "recency": {
            "score": round(recency, 1),
            "basis": recency_note or "Publication date unavailable.",
            "basis_type": "metadata",
        },
        "methodological_transparency": {
            "score": round(methodological_score, 1),
            "basis": methodological_basis,
            "basis_type": "heuristic",
        },
        "authority_expertise": {
            "score": round(authority_score, 1),
            "basis": "; ".join(signals[:2]) or "Domain authority is not established.",
            "basis_type": "metadata",
        },
        "independence": {
            "score": round(independence_score, 1),
            "basis": independence_basis,
            "basis_type": "heuristic",
        },
        "evidence_quality": {
            "score": round(evidence_quality_score, 1),
            "basis": evidence_basis,
            "basis_type": "heuristic",
        },
        "conflict_of_interest": {
            "score": round(conflict_score, 1),
            "basis": conflict_basis + " Lower score means stronger potential conflict.",
            "basis_type": "heuristic",
        },
    }

    return {
        "heuristic_relevance": round(heuristic_relevance, 1),
        "authority_score": authority_score,
        "authority_level": authority_level,
        "recency_score": recency,
        "indicators_score": round(indicator_points * 2.2, 1),
        "credibility_score": credibility_score,
        "credibility_level": level,
        "signals": signals,
        "concerns": concerns,
        "criteria": criteria,
    }


def _level_score(level: str) -> float:
    return {"high": 85.0, "medium": 60.0, "low": 35.0}.get(level, 55.0)


def blend_evaluations(
    sources: list[dict[str, Any]],
    judgements: list[LLMSourceJudgement],
    baseline: dict[str, dict[str, Any]],
) -> list[SourceEvaluation]:
    by_id = {judgement.source_id: judgement for judgement in judgements}
    evaluations: list[SourceEvaluation] = []
    for source in sources:
        source_id = str(source["id"])
        base = baseline[source_id]
        llm = by_id.get(source_id)
        concerns = list(base["concerns"])
        if llm is not None:
            relevance = round(0.6 * llm.relevance_score + 0.4 * base["heuristic_relevance"], 1)
            llm_level = llm.credibility_level
            base_level = base["credibility_level"]
            # Model judgement cannot raise a source above the domain/metadata ceiling.
            if LEVEL_RANK.get(llm_level, 1) > LEVEL_RANK.get(base_level, 1):
                credibility_level = base_level
                concerns.append(
                    f"Model credibility rating ({llm_level}) was capped to {base_level} by domain and metadata signals"
                )
            else:
                credibility_level = llm_level
            credibility_score = round(0.5 * base["credibility_score"] + 0.5 * _level_score(credibility_level), 1)
            llm_notes = llm.credibility_notes
            concerns.append("Credibility is an automated screening assessment, not a verified rating")
            if credibility_level == "low":
                concerns.append("LLM screener or metadata signals flagged low credibility indicators")
        else:
            relevance = round(base["heuristic_relevance"], 1)
            credibility_level = base["credibility_level"]
            credibility_score = base["credibility_score"]
            llm_notes = ""
        content_len = len(str(source.get("extracted_content") or source.get("snippet") or "").strip())
        has_content = content_len >= MIN_CONTENT_CHARS
        verified_content = bool(source.get("verified_content", True))
        source_class = classify_source_class(
            str(source.get("domain") or domain_of(str(source.get("url") or ""))),
            str(source.get("source_type") or "other"),
        )
        rejection_reasons: list[str] = []
        if not verified_content:
            rejection_reasons.append("Page content was not verified from the fetched page")
        if not has_content:
            rejection_reasons.append("Insufficient extractable text for evidence use")
        if relevance < SCREENING_THRESHOLD:
            rejection_reasons.append(f"Relevance below the screening threshold ({SCREENING_THRESHOLD:.0f})")
        if credibility_level == "low":
            rejection_reasons.append("Credibility screening rated the source low")
        accepted = not rejection_reasons
        if not has_content:
            concerns.append("Insufficient extractable text for evidence use")
        if not verified_content:
            concerns.append("Page content was not verified from the fetched page")
        if relevance < SCREENING_THRESHOLD:
            concerns.append(f"Relevance below the screening threshold ({SCREENING_THRESHOLD:.0f})")
        criteria = {key: dict(value) for key, value in (base.get("criteria") or {}).items()}
        if llm is not None:
            if "relevance" in criteria:
                criteria["relevance"] = {
                    **criteria["relevance"],
                    "score": round(0.6 * llm.relevance_score + 0.4 * float(criteria["relevance"]["score"]), 1),
                    "basis": (llm.credibility_notes or criteria["relevance"].get("basis") or "") + " Relevance combines heuristic overlap with model judgement.",
                    "basis_type": "llm_assessment",
                }
            if "authority_expertise" in criteria:
                criteria["authority_expertise"] = {
                    **criteria["authority_expertise"],
                    "score": round(0.75 * _level_score(credibility_level) + 0.25 * float(criteria["authority_expertise"]["score"]), 1),
                    "basis": (llm.credibility_notes or "") + " Model judgement is an assessment, not proof of trust.",
                    "basis_type": "llm_assessment",
                }
        evaluations.append(
            SourceEvaluation(
                source_id=source_id,
                relevance_score=max(0.0, min(100.0, relevance)),
                credibility_score=max(0.0, min(100.0, credibility_score)),
                credibility_level=credibility_level,  # type: ignore[arg-type]
                is_relevant=relevance >= SCREENING_THRESHOLD,
                accepted=accepted,
                source_class=source_class,
                rejection_reasons=rejection_reasons,
                signals=list(dict.fromkeys(base["signals"])),
                concerns=list(dict.fromkeys(concerns)),
                criteria=criteria,
                disclaimer=(
                    "Automated screening assessment based on available metadata, extracted text and model judgement. "
                    "It is not an independently verified credibility rating."
                ),
            )
        )
    return evaluations


class SourceEvaluator:
    """Scores and filters sources. LLM judgement is blended with transparent heuristics."""

    def __init__(self, llm: StructuredLLM) -> None:
        self.llm = llm

    async def evaluate(
        self,
        config: ResearchConfigSchema,
        sources: list[dict[str, Any]],
        *,
        batch_size: int = 10,
    ) -> tuple[list[SourceEvaluation], bool]:
        """Return evaluations aligned with ``sources`` and whether the LLM screening ran."""
        question_terms = _tokens(
            " ".join(
                str(question.get("text", "")) for question in sources if question.get("question_text")
            )
        )
        del question_terms  # reserved for future per-question weighting
        baseline = {str(source["id"]): heuristic_evaluation(source, config) for source in sources}

        judgements: list[LLMSourceJudgement] = []
        llm_ok = True
        chunks = [sources[i : i + batch_size] for i in range(0, len(sources), batch_size)]
        for chunk in chunks:
            prompt_sources = [{**source, "id": str(source["id"])} for source in chunk]
            try:
                batch = await self.llm.structured(
                    SourceEvaluationBatch,
                    system=EVALUATOR_SYSTEM,
                    user=evaluator_prompt(config, prompt_sources),
                )
                valid_ids = {str(source["id"]) for source in chunk}
                judgements.extend(item for item in batch.evaluations if item.source_id in valid_ids)
            except Exception as exc:  # noqa: BLE001 - fall back to explainable heuristics, with a flag
                logger.warning("LLM source screening failed for a batch; using heuristics only: %s", exc)
                llm_ok = False
        # If a chunk failed, evaluate remaining sources without LLM judgement.
        evaluations = blend_evaluations(sources, judgements, baseline)
        return evaluations, llm_ok
